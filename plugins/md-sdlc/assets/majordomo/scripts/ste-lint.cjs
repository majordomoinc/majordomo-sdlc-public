#!/usr/bin/env node
/*
 * ste-lint.cjs - ASD-STE100 style checker for Majordomo SDLC artifacts
 * (spec.md and plan.md, when STE-100 is on for an execution).
 *
 * Rules: see skills/ste100-writing-rules.md in the md-sdlc-sample plugin. It checks
 * only the sentence and word forms; it cannot check meaning.
 * No dependencies. Node 18 or later.
 *
 * Usage:
 *   node ste-lint.cjs <file.md> [more files] [--json] [--fail-on-hard] [--mode strict|relaxed|exempt]
 *   cat file.md | node ste-lint.cjs [--json]
 *
 * Exit codes:
 *   0  done (default: report only, even when hard findings exist)
 *   1  hard findings exist and --fail-on-hard was given
 *   2  usage error or unreadable file
 */
'use strict';

const fs = require('fs');

const LIMITS = { strict: 20, relaxed: 25 };
const MODES = ['strict', 'relaxed', 'exempt'];

// Default mode per section heading, used when a heading has no
// <!-- ste: ... --> marker. Matched as a lowercase prefix; longest wins.
// Keep in sync with ste100-writing-rules.md section 7.
const DEFAULT_MODES = [
  ['user scenarios', 'strict'],
  ['user story', 'strict'],
  ['edge cases', 'strict'],
  ['failure and empty cases', 'exempt'],
  ['term definitions', 'relaxed'],
  ['decisions', 'relaxed'],
  ['trap tables', 'exempt'],
  ['failure modes', 'exempt'],
  ['optional and empty values', 'exempt'],
  ['hidden side effects', 'exempt'],
  ['ui states', 'exempt'],
  ['trap table coverage', 'exempt'],
  ['trap checklist', 'exempt'],
  ['requirements', 'strict'],
  ['functional requirements', 'strict'],
  ['non-functional requirements', 'strict'],
  ['key entities', 'relaxed'],
  ['success criteria', 'strict'],
  ['measurable outcomes', 'strict'],
  ['assumptions', 'relaxed'],
  ['constraints', 'strict'],
  ['out of scope', 'strict'],
  ['risks', 'relaxed'],
  ['open questions', 'relaxed'],
  ['summary', 'relaxed'],
  ['technical context', 'exempt'],
  ['architecture impact', 'strict'],
  ['dependencies', 'relaxed'],
  ['migration steps', 'strict'],
  ['testing strategy', 'strict'],
  ['rollback strategy', 'strict'],
  ['implementation phases', 'relaxed'],
  ['tasks', 'relaxed'],
  ['execution order', 'strict'],
  ['technical risks', 'relaxed'],
  ['complexity analysis', 'relaxed'],
  ['coverage traceability', 'exempt'],
  ['unit test cases', 'strict'],
];

const VAGUE = [
  'gracefully', 'appropriately', 'appropriate', 'properly', 'correctly',
  'fast', 'quickly', 'efficient', 'efficiently', 'performant',
  'robust', 'reliable', 'reliably', 'resilient',
  'reasonable', 'reasonably', 'adequate', 'adequately', 'sufficient', 'sufficiently',
  'user-friendly', 'intuitive', 'intuitively', 'simple', 'easy', 'easily', 'seamless', 'seamlessly',
  'some', 'several', 'many', 'few', 'various',
  'as needed', 'if necessary', 'where applicable', 'when appropriate', 'and so on', 'etc',
];

const MARKETING = [
  'powerful', 'cutting-edge', 'best-in-class', 'world-class', 'state-of-the-art',
  'next-generation', 'blazing', 'leverage', 'leverages', 'leveraged', 'leveraging',
];

const PHRASAL = [
  ['set up', /\b(set|sets|setting)\s+up\b/i, 'create, configure'],
  ['carry out', /\b(carry|carries|carried|carrying)\s+out\b/i, 'do, run'],
  ['find out', /\b(find|finds|found|finding)\s+out\b/i, 'determine'],
  ['look into', /\b(look|looks|looked|looking)\s+into\b/i, 'examine'],
  ['go through', /\b(go|goes|went|going|gone)\s+through\b/i, 'examine'],
  ['fill in', /\b(fill|fills|filled|filling)\s+in\b/i, 'enter, complete'],
  ['turn on/off', /\b(turn|turns|turned|turning)\s+(on|off)\b/i, 'enable, disable'],
  ['get rid of', /\b(get|gets|got|getting)\s+rid\s+of\b/i, 'remove'],
  ['come up with', /\b(come|comes|came|coming)\s+up\s+with\b/i, 'make, propose'],
  ['deal with', /\b(deal|deals|dealt|dealing)\s+with\b/i, 'the exact action'],
  ['take care of', /\b(take|takes|took|taking|taken)\s+care\s+of\b/i, 'the exact action'],
];

const NOMINAL = [
  /\b(perform|performs|performed|performing|conduct|conducts|conducted|conducting|do|does|did|doing|make|makes|made|making|carry out|carries out|carried out)\s+(an?\s+|the\s+)?\w+(tion|sion|ment|sis|ance|ence)\b/i,
  /\bprovid(e|es|ed|ing)\s+support\s+for\b/i,
];

const PASSIVE = /\b(is|are|was|were|be|been|being)\s+(\w+ly\s+)?(\w+ed|written|sent|done|given|taken|shown|known|made|built|run|thrown|chosen|hidden)\b/i;
const PRESENT_PERFECT = /\b(has|have)\s+(been\s+)?(\w+ed|written|sent|done|given|taken|shown|made|built|run|seen)\b/i;
const KEYWORDS = /\b(MUST NOT|SHOULD NOT|MUST|SHOULD|MAY)\b/g;
const LOWER_KEYWORD = /\b(must|should|shall)\b/;

// Reference fields hold lists of IDs, not prose. Their units are exempt
// (ste100-writing-rules.md section 3), for example
// "- **Traces to**: User Story 5 Scenario 1; FR-004; T003, T008".
const REFERENCE_FIELD = /^\s*\*\*(traces to|covers|depends on|references|refs|related)\*\*\s*:/i;

// Plan task prefix: optional checkbox, task ID, and bracket tags such as
// "[P]" or "[Test]". These are identifiers, not words (section 3).
const TASK_PREFIX = /^(\[[ xX]\]\s+)?T\d+\b(\s*\[[^\]]*\])*\s*/;

function escapeRe(s) {
  return s.replace(/[.*+?^${}()|[\]\\/-]/g, '\\$&');
}

function wordListRe(words) {
  return new RegExp('(?<![\\w-])(' + words.map(escapeRe).join('|') + ')(?![\\w-])', 'gi');
}

const VAGUE_RE = wordListRe(VAGUE);
const MARKETING_RE = wordListRe(MARKETING);

function defaultModeFor(heading) {
  const h = heading.toLowerCase().replace(/[*_`]/g, '').trim();
  let best = null;
  for (const [prefix, mode] of DEFAULT_MODES) {
    if (h.startsWith(prefix) && (!best || prefix.length > best[0].length)) best = [prefix, mode];
  }
  return best ? best[1] : null;
}

/** Split a Markdown document into lintable units (paragraphs and list items). */
function parseUnits(text, opts) {
  const lines = text.split(/\r?\n/);
  const hasHeadings = lines.some((l) => /^#{1,6}\s/.test(l));
  const preambleMode = opts.mode || (hasHeadings ? 'exempt' : 'strict');
  const stack = []; // { level, mode, title }
  const units = [];
  let pending = null;
  let inFence = false;
  let inComment = false;
  let inTable = false;

  const currentMode = () => (opts.mode ? opts.mode : stack.length ? stack[stack.length - 1].mode : preambleMode);
  const currentSection = () => (stack.length ? stack[stack.length - 1].title : '(header)');
  const flush = () => {
    if (pending && pending.text.trim()) units.push(pending);
    pending = null;
  };

  const tableDelimiter = /^\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?\s*$/;
  lines.forEach((line, i) => {
    const lineNo = i + 1;
    if (!line.includes("|")) inTable = false;
    if (inFence) {
      if (/^\s*(```|~~~)/.test(line)) inFence = false;
      return;
    }
    if (/^\s*(```|~~~)/.test(line)) { flush(); inFence = true; return; }
    if (inComment) {
      if (line.includes('-->')) inComment = false;
      return;
    }
    const marker = line.match(/^\s*<!--\s*ste:\s*(strict|relaxed|exempt)\s*-->\s*$/i);
    if (marker) {
      flush();
      if (stack.length && !opts.mode) stack[stack.length - 1].mode = marker[1].toLowerCase();
      return;
    }
    if (/^\s*<!--/.test(line)) {
      flush();
      if (!line.includes('-->')) inComment = true;
      return;
    }
    const heading = line.match(/^(#{1,6})\s+(.*?)\s*#*\s*$/);
    if (heading) {
      flush();
      const level = heading[1].length;
      const title = heading[2];
      if (level === 1) { stack.length = 0; return; }
      while (stack.length && stack[stack.length - 1].level >= level) stack.pop();
      const inherited = stack.length ? stack[stack.length - 1].mode : 'strict';
      stack.push({ level, title, mode: defaultModeFor(title) || inherited });
      return;
    }
    if (line.includes('|') && tableDelimiter.test(lines[i + 1] || '')) {
      flush();
      inTable = true;
      return; // Column labels are not prose.
    }
    if (inTable) {
      if (tableDelimiter.test(line)) return;
      const cells = line.match(/`+[^`]+`+|\\\||[^|`\\]+|[\\`]|\|/g) || [];
      let cell = '';
      for (const token of [...cells, '|']) {
        if (token !== '|') {
          cell += token;
          continue;
        }
        if (cell.trim()) {
          units.push({ kind: 'item', text: cell.trim(), line: lineNo, mode: currentMode(), section: currentSection() });
        }
        cell = '';
      }
      return;
    }
    if (/^\s*(-{3,}|\*{3,}|_{3,})\s*$/.test(line)) { flush(); return; }
    if (!line.trim()) { flush(); return; }
    const item = line.match(/^\s*([-*+]|\d+[.)])\s+(.*)$/);
    if (item) {
      flush();
      pending = { kind: 'item', text: item[2], line: lineNo, mode: currentMode(), section: currentSection() };
      return;
    }
    if (pending) pending.text += ' ' + line.trim();
    else pending = { kind: 'para', text: line.trim(), line: lineNo, mode: currentMode(), section: currentSection() };
  });
  flush();
  return units;
}

/** Split a unit into sentences. Returns [{ display, check }]. */
function splitSentences(text) {
  const spans = [];
  let s = text.replace(/`+[^`\n]+`+|"(?:\\.|[^"\\\n])*"|“[^”\n]*”|(?<![\w’'])'(?:\\.|[^'\\\n])*'(?![\w’'])|‘[^’\n]*’/g, (span) => {
    spans.push(span);
    return '\u0001' + (spans.length - 1) + '\u0002';
  });
  s = s.replace(TASK_PREFIX, ''); // task checkbox, task ID, and tags
  s = s.replace(/^\[[ xX]\]\s+/, ''); // task checkbox
  s = s.replace(/\b(e\.g|i\.e|etc|vs|approx|incl|cf|no)\./gi, (m) => m.replace(/\./g, '\u0003'));
  // "Done when:" is a field label that starts the task's check. The action
  // and the check are separate sentences, and the label is not counted.
  const parts = s
    .split(/\s*\bDone when:\s*/)
    .flatMap((seg) => seg.split(/(?<=[.!?])\s+(?=["'(\[*\u0001A-Z0-9])/));
  return parts
    .map((p) => p.trim())
    .filter(Boolean)
    .map((p) => {
      const restored = p.replace(/\u0003/g, '.');
      const display = restored.replace(/\u0001(\d+)\u0002/g, (_, n) => spans[Number(n)]);
      const check = restored
        .replace(/\u0001(\d+)\u0002/g, (_, n) => spans[Number(n)].startsWith('`') ? ' CODE ' : ' ')
        .replace(/\[NEEDS CLARIFICATION[^\]]*\]/gi, ' CLARIFY ')
        .replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1')
        .replace(/https?:\/\/\S+/g, ' URL ')
        .replace(/\*\*[^*]{1,40}\*\*:/g, ' ')
        .replace(/\*\*(Given|When|Then|And|But)\*\*/gi, ' ') // scenario labels are exempt (rules section 3)
        .replace(/[*]+/g, '')
        .replace(/\s+/g, ' ')
        .trim();
      return { display, check };
    })
    .filter((x) => x.check);
}

function countWords(s) {
  return s.split(/\s+/).filter((w) => /[A-Za-z0-9]/.test(w)).length;
}

// A sentence that states a condition, an exception, a null case, or a side
// effect may use the relaxed limit in every mode (ste100-writing-rules.md rule S1a): a
// condition must never be cut to make a sentence shorter.
const CONDITION = /\b(if|unless|only when|except|by default|null|none|nil|undefined)\b/i;

function checkSentence(check, mode, add, display = check) {
  const strict = mode === 'strict';
  const sevStrict = strict ? 'hard' : 'advisory';

  const n = countWords(check);
  const limit = mode !== 'exempt' && (CONDITION.test(check) || CONDITION.test(display))
    ? Math.max(LIMITS[mode], LIMITS.relaxed)
    : LIMITS[mode];
  if (n > limit) add('sentence-length', 'hard', `${n} words (limit ${limit}). Split the sentence. Do not drop content or conditions.`);

  if (check.includes(';')) add('semicolon', 'hard', 'Semicolon. Write two sentences.');

  if (strict && /\?\s*$/.test(check)) add('question', 'hard', 'Question in a strict section. Write: "If <condition>, the system MUST <result>."');

  const seen = new Set();
  for (const m of check.matchAll(VAGUE_RE)) {
    const w = m[1].toLowerCase();
    if (seen.has(w)) continue;
    seen.add(w);
    if (w === 'etc') add('vague-word', sevStrict, '"etc." Write the complete list.');
    else add('vague-word', sevStrict, `"${m[1]}" is vague. Give an exact value, condition, or action.`);
  }

  if (/\band\/or\b/i.test(check)) add('and-or', sevStrict, '"and/or" is ambiguous. Use "and", "or", or "one or both of".');

  for (const [name, re, instead] of PHRASAL) {
    if (re.test(check)) add('phrasal-verb', sevStrict, `"${name}" is a phrasal verb. Use: ${instead}.`);
  }

  for (const re of NOMINAL) {
    const m = check.match(re);
    if (m) add('nominalization', sevStrict, `"${m[0]}": use the verb directly.`);
  }

  const seenM = new Set();
  for (const m of check.matchAll(MARKETING_RE)) {
    const w = m[1].toLowerCase();
    if (seenM.has(w)) continue;
    seenM.add(w);
    add('marketing-word', sevStrict, `"${m[1]}" is a marketing word. Remove it or state the fact.`);
  }

  const lower = check.match(LOWER_KEYWORD);
  if (lower) add('lowercase-keyword', sevStrict, `Lowercase "${lower[1]}". Use MUST, SHOULD, or MAY in capitals.`);

  if (/\bneeds? to\b/i.test(check)) add('lowercase-keyword', 'advisory', '"needs to" hides the requirement strength. Use MUST, SHOULD, or MAY.');

  const kw = check.match(KEYWORDS) || [];
  if (strict && kw.length > 1) add('multiple-keywords', 'advisory', `${kw.length} requirement keywords in one sentence. Write one requirement per sentence.`);

  if (strict && (check.match(/\band\b/gi) || []).length >= 2) add('multi-instruction', 'advisory', 'Several "and". This can be more than one instruction.');

  if (strict && /\bhandl(e|es|ed|ing)\b/i.test(check)) add('vague-verb', 'advisory', '"handle" does not say what to do. Use the exact action: validate, reject, store, ...');

  if (PASSIVE.test(check)) add('passive', 'advisory', 'Passive voice. Name the actor if it is known.');

  if (PRESENT_PERFECT.test(check)) add('present-perfect', 'advisory', 'Present perfect tense. Use a simple tense.');
}

/** Lint Markdown text. Returns { sentences, hard, advisory, findings }. */
function lintText(text, opts = {}) {
  const findings = [];
  let sentences = 0;
  for (const unit of parseUnits(text, opts)) {
    if (unit.mode === 'exempt') continue;
    if (REFERENCE_FIELD.test(unit.text)) continue;
    const sents = splitSentences(unit.text);
    if (unit.kind === 'para' && sents.length > 6) {
      findings.push({
        line: unit.line, section: unit.section, mode: unit.mode, rule: 'paragraph-length', severity: 'hard',
        message: `${sents.length} sentences in one paragraph (limit 6). Split by topic or use a list.`,
        text: unit.text.length > 120 ? unit.text.slice(0, 117) + '...' : unit.text,
      });
    }
    for (const s of sents) {
      sentences++;
      checkSentence(s.check, unit.mode, (rule, severity, message) => {
        findings.push({ line: unit.line, section: unit.section, mode: unit.mode, rule, severity, message, text: s.display });
      }, s.display);
    }
  }
  const hard = findings.filter((f) => f.severity === 'hard').length;
  return { sentences, hard, advisory: findings.length - hard, findings };
}

function formatHuman(results) {
  const out = [];
  let hard = 0;
  let adv = 0;
  for (const r of results) {
    hard += r.hard;
    adv += r.advisory;
    out.push(`${r.file}: ${r.hard} hard, ${r.advisory} advisory (${r.sentences} sentences checked)`);
    for (const f of r.findings) {
      out.push(`  line ${f.line} [${f.mode}] ${f.severity.toUpperCase()} ${f.rule}: ${f.message}`);
      out.push(`      "${f.text.length > 140 ? f.text.slice(0, 137) + '...' : f.text}"`);
    }
  }
  out.push(hard ? `Result: ${hard} hard finding(s) to fix, ${adv} advisory.` : `Result: no hard findings, ${adv} advisory.`);
  return out.join('\n');
}

function parseArgs(argv) {
  const opts = { files: [], json: false, failOnHard: false, mode: null, help: false };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--json') opts.json = true;
    else if (a === '--fail-on-hard') opts.failOnHard = true;
    else if (a === '-h' || a === '--help') opts.help = true;
    else if (a === '--mode') opts.mode = argv[++i];
    else if (a.startsWith('--mode=')) opts.mode = a.slice(7);
    else if (a.startsWith('-')) throw new Error(`Unknown option: ${a}`);
    else opts.files.push(a);
  }
  if (opts.mode && !MODES.includes(opts.mode)) throw new Error(`--mode must be one of: ${MODES.join(', ')}`);
  return opts;
}

function main(argv) {
  let opts;
  try {
    opts = parseArgs(argv);
  } catch (e) {
    process.stderr.write(`ste-lint: ${e.message}\n`);
    return 2;
  }
  if (opts.help) {
    process.stdout.write('Usage: node ste-lint.cjs <file.md>... [--json] [--fail-on-hard] [--mode strict|relaxed|exempt]\n');
    return 0;
  }
  const inputs = [];
  try {
    if (opts.files.length) for (const f of opts.files) inputs.push([f, fs.readFileSync(f, 'utf8')]);
    else inputs.push(['<stdin>', fs.readFileSync(0, 'utf8')]);
  } catch (e) {
    process.stderr.write(`ste-lint: cannot read input: ${e.message}\n`);
    return 2;
  }
  const results = inputs.map(([file, text]) => ({ file, ...lintText(text, { mode: opts.mode }) }));
  const hard = results.reduce((n, r) => n + r.hard, 0);
  const advisory = results.reduce((n, r) => n + r.advisory, 0);
  if (opts.json) process.stdout.write(JSON.stringify({ version: 1, hard, advisory, files: results }, null, 2) + '\n');
  else process.stdout.write(formatHuman(results) + '\n');
  return opts.failOnHard && hard > 0 ? 1 : 0;
}

module.exports = { lintText, parseUnits, splitSentences, countWords, defaultModeFor };

if (require.main === module) {
  process.exitCode = main(process.argv.slice(2));
}
