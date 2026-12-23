"""
syncer.py -- /sync, the per-run report, and the startup restore
(spec Part 2 §2.5, Part 3 §3.5, Part 4 §4.4).

`report_run()` runs after every stage run and /review: it sends one stage.run
(the run's model, tokens and session; for a review, the digest of the review file
it judged) and no file. A run is not a version; north costs it either way.

`sync()` sends the LATEST local version of one stage, or of every unsynced
stage, as ONE stage.artifact: the files, `based_on` (the upstream digests the
artifact was built from), `run_ids` (its generate run and latest review), the
shas and the score. North allocates the version number and answers with it
and the digest. Local files are checked before any event leaves, and then the
implementation's commit (its branch_sha) is pushed to the work branch, so north
never records code that is not on the branch; the inputs
(`based_on` against the upstream versions north holds) are north's to check,
so a refused stage comes back as north's `input_mismatch` with its digests.
The version is marked synced once its stage.artifact is accepted. The first
rejection stops the stages after it (the ones before it stay synced). If north
is unreachable or fails the request (5xx, timeout) the remaining events are
parked in the outbox and the stage is reported `queued` (not synced) with
north's answer; a later sync resends the stage's latest version itself, so a
queued artifact of a stage being synced leaves the outbox first. Events queued
earlier go before anything new; if one of them still cannot be delivered, the
new events queue behind it rather than reach north without what they refer to
(a stage.artifact sent ahead of its review's stage.run would be refused as
review_missing). A queued stage.artifact north keeps failing holds nothing back:
no other event depends on it (see Outbox.drain_to). After a sync that reached
north, north's sync-status (`report_sync_status`) is shown.

Per-stage result: {stage, version, accepted, queued, duplicate, store_ref,
north_version, digest} on success, or {..., accepted: False, reason, message,
[missing_stage|file|upstream_stage, based_on_digest, latest_digest]}. reason is one of: ordering,
input_mismatch, review_missing, review_conflict, hash_mismatch, file_too_large,
not_authenticated, unavailable (queued), not_sent (stopped by an earlier
rejection), no_local_version, not_reviewed, missing_file, push_failed (the
implementation commit could not be pushed), or another north error code.
"""
from __future__ import annotations

import os
from typing import Callable, Dict, List, Optional, Tuple

from . import events as ev
from .config import Config
from .transport import (FileTooLargeRejected, HashMismatchRejected, InputMismatchRejected, NotAuthenticated,
                        OrderingRejected, Outbox, Rejected, ScopeRequired, SendResult, Transport, TransportError,
                        TransportUnavailable, describe_event, describe_failure)
from .versions import VersionStore, split_version_path


def _drain_first(outbox: Outbox, transport: Transport, say: Optional[Callable[[str], object]] = None) -> Optional[str]:
    """Send the events queued earlier. Returns why new events must queue behind them (an event the
    drain could not deliver and stopped at), or None when nothing holds them back: the queue is
    empty, or only holds stage.artifact events north still fails (they hold nothing back). With
    `say`, the queued events north refused for good, and the queued stage.artifact events it
    still fails, are reported."""
    if not outbox.pending():
        return None
    _, dropped = outbox.drain_to(transport)
    if say is not None:
        for e, reason in dropped:
            say(f"warning: a queued {describe_event(e)} was refused by north and dropped ({reason})")
        for e, exc in outbox.stuck:
            say(f"warning: a queued {describe_event(e)} is still not accepted by north "
                f"({describe_failure(exc)}); it stays queued")
    if outbox.stopped_by is None:
        return None
    blocker, exc = outbox.stopped_by
    n = len(outbox.pending())
    return f"{n} event(s) queued earlier are not delivered yet, starting with {describe_event(blocker)}: " \
           f"{describe_failure(exc)}"


def _result(stage: str, version: Optional[int], accepted: bool, **extra) -> dict:
    r = {"stage": stage, "version": version, "accepted": accepted, "queued": False}
    r.update(extra)
    return r


def _describe_version_files(store: VersionStore, stage: str, version: dict, max_inline: int) -> List[dict]:
    """Descriptors for every file of a version. `path` is the name inside the
    stage's store directory (§4.7); FileTooLarge names the version-relative path."""
    out = []
    for f in version["files"]:
        top, rest = split_version_path(f["path"])
        root = os.path.join(store.dir, top) if top else store.dir
        try:
            out.append(ev.describe_file(root, rest, f["kind"], max_inline))
        except ev.FileTooLarge as e:
            raise ev.FileTooLarge(f["path"], e.size, e.limit) from None
    return out


def _artifact_event(cfg: Config, stage: str, v: dict, files: List[dict], branch_sha: Optional[str]) -> dict:
    """The one stage.artifact of a /sync <stage> (§2.5, §4.4)."""
    return ev.stage_artifact_event(
        cfg.execution_id, stage, files, based_on=v.get("based_on") or {}, run_ids=VersionStore.sync_run_ids(v),
        branch_sha=branch_sha, target_sha=v.get("target_sha"), score=v.get("score"),
        rubric_version=v.get("rubric_version"), session_id=v.get("session_id", ""), mode=cfg.mode)


def report_run(transport: Transport, cfg: Config, run: dict, outbox: Optional[Outbox] = None) -> dict:
    """Send one stage.run (a generate or review run) to north; no file. Never raises.

    Returns {stage, run_id, reported, queued} plus {reason, message} when north
    refused, or {error} (why) when queued. Events queued earlier go first; if one is
    still waiting, this one is queued behind it so north sees the events in order. A
    queued stage.artifact north keeps failing does not hold it back: no run depends on
    an artifact."""
    outbox = outbox if outbox is not None else Outbox(cfg.outbox_dir)
    out = {"stage": run.get("stage"), "run_id": run.get("run_id"), "reported": False, "queued": False}
    event = ev.stage_run_event(cfg.execution_id, run, mode=cfg.mode)
    blocked = _drain_first(outbox, transport)
    if blocked is not None:
        outbox.append(event)
        out.update(queued=True, error=blocked)
        return out
    try:
        transport.send(event)
    except (TransportUnavailable, ScopeRequired) as e:
        outbox.append(event)
        out.update(queued=True, error=describe_failure(e))
        return out
    except Rejected as e:
        out.update(reason=e.reason, message=str(e))
        return out
    out["reported"] = True
    return out


def sync(store: VersionStore, transport: Transport, cfg: Config, stage: Optional[str] = None,
         branch_sha_fn: Optional[Callable[[], Optional[str]]] = None, say: Callable[[str], object] = print,
         outbox: Optional[Outbox] = None,
         publish_fn: Optional[Callable[[str], Tuple[str, str]]] = None) -> List[dict]:
    """Send the latest local version of `stage`, or of every unsynced stage.
    `branch_sha_fn()` supplies HEAD only for a version that recorded no branch_sha.
    `publish_fn(sha)` puts the implementation's commit on the work branch first
    (gitops.publish_commit's (state, detail)); None skips the push."""
    outbox = outbox if outbox is not None else Outbox(cfg.outbox_dir)

    if stage is not None:
        if stage not in ev.STAGES:
            raise ValueError(f"unknown stage {stage!r} (expected one of {', '.join(ev.STAGES)})")
        targets = [stage]
    else:
        targets = store.unsynced_stages()
        if not targets:
            say("Nothing to sync: every stage's latest local version is already synced.")
            return []

    # 1. Pre-validate EVERY local file of EVERY stage before sending anything. The
    # inputs (based_on) are north's to check: it holds the latest upstream digests.
    prepared: Dict[str, List[dict]] = {}
    versions: Dict[str, dict] = {}
    branch_shas: Dict[str, Optional[str]] = {}
    problems: Dict[str, dict] = {}
    for st in targets:
        v = store.latest(st)
        if v is None:
            problems[st] = _result(st, None, False, reason="no_local_version",
                                   message=f"no local version of '{st}' to sync; run its command first")
            continue
        versions[st] = v
        if not store.is_reviewed(v):
            problems[st] = _result(st, v["version"], False, reason="not_reviewed",
                                   message=f"{st} v{v['version']} has not been reviewed; run /review {st} first")
            continue
        try:
            prepared[st] = _describe_version_files(store, st, v, cfg.max_inline_bytes)
        except ev.FileTooLarge as e:
            problems[st] = _result(st, v["version"], False, reason="file_too_large", message=str(e), file=e.path)
            continue
        except OSError as e:
            problems[st] = _result(st, v["version"], False, reason="missing_file",
                                   message=f"cannot read a file of {st} v{v['version']}: {e}")
            continue
        branch_shas[st] = v.get("branch_sha") or (branch_sha_fn() if branch_sha_fn else None) or None

    # 1b. The implementation's commit goes to the work branch before north records it as
    # branch_sha, so a synced implementation is always code the PR (and north's
    # code_changed check) can see. A failed push sends nothing, like a local problem.
    impl_sha = branch_shas.get("implementation")
    if not problems and publish_fn is not None and impl_sha:
        state, detail = publish_fn(impl_sha)
        if state == "failed":
            problems["implementation"] = _result(
                "implementation", versions["implementation"]["version"], False, reason="push_failed",
                message=f"couldn't push its commit {impl_sha[:8]} to {cfg.branch}: {detail}")
        elif state == "pushed":
            say(f"implementation: pushed {impl_sha[:8]} to {cfg.branch}")
        elif state == "behind":
            say(f"warning: {detail}")
    if problems:
        results = []
        for st in targets:
            if st in problems:
                say(f"{st}: not synced - {problems[st]['message']}")
                results.append(problems[st])
            else:
                results.append(_result(st, versions[st]["version"], False, reason="not_sent",
                                       message="nothing was sent because another stage failed validation"))
        say("Nothing was sent to north.")
        return results

    # 2. Events queued earlier go first (same ids as a resend, so no duplicates matter). A queued
    # artifact of a stage sent below is either this same event or an older version: it leaves
    # the queue, so it is neither sent twice nor delivered after the newer version.
    sending = set(targets)
    outbox.remove(lambda e: e.get("type") == ev.EV_ARTIFACT
                  and isinstance(e.get("payload"), dict) and e["payload"].get("stage") in sending)
    why = _drain_first(outbox, transport, say)          # why new events must queue, or None
    if why is not None and not isinstance(outbox.stopped_by[1], TransportUnavailable):
        why = None      # not_authenticated / scope: the artifact gets the same refusal, reported below
    if why is not None:
        say(f"Not sending now: {why}. Queuing this sync behind them so north gets the events in order.")

    # 3. Send stage by stage, in stage order.
    results: List[dict] = []
    offline = why is not None
    stopped = False
    reached = False                                     # north answered at least one stage
    for st in targets:
        v = versions[st]
        if stopped:
            results.append(_result(st, v["version"], False, reason="not_sent",
                                   message="not sent: an earlier stage was rejected"))
            continue
        events = [_artifact_event(cfg, st, v, prepared[st], branch_shas[st])]
        accepted_artifact: Optional[SendResult] = None
        queued_events = 0
        rejection: Optional[Rejected] = None
        for event in events:
            if offline:
                outbox.append(event)
                queued_events += 1
                continue
            try:
                res = transport.send(event)
            except TransportUnavailable as e:
                offline = True
                why = describe_failure(e)
                say(f"{st} v{v['version']} was not delivered: {why}; queuing the remaining events locally.")
                outbox.append(event)
                queued_events += 1
                continue
            except Rejected as e:
                rejection = e
                break
            if event["type"] == ev.EV_ARTIFACT:
                accepted_artifact = res
                store.mark_synced(st, v["version"], res.store_ref, res.version, res.digest)

        if rejection is not None:
            r = _result(st, v["version"], False, reason=rejection.reason, message=str(rejection))
            if isinstance(rejection, OrderingRejected):
                r["missing_stage"] = rejection.missing_stage
            if isinstance(rejection, (FileTooLargeRejected, HashMismatchRejected)):
                r["file"] = rejection.file
            if isinstance(rejection, InputMismatchRejected):
                r.update(upstream_stage=rejection.upstream_stage, based_on_digest=rejection.based_on_digest,
                         latest_digest=rejection.latest_digest)
            results.append(r)
            say(f"{st} v{v['version']}: rejected by north ({rejection.reason}): {rejection}")
            stopped = True
            reached = reached or not isinstance(rejection, (NotAuthenticated, ScopeRequired))
        elif accepted_artifact is not None:
            reached = True
            r = _result(st, v["version"], True, store_ref=accepted_artifact.store_ref,
                        duplicate=accepted_artifact.duplicate, queued_events=queued_events,
                        north_version=accepted_artifact.version, digest=accepted_artifact.digest)
            r["queued"] = queued_events > 0
            results.append(r)
            north_v = f" as north v{accepted_artifact.version}" if accepted_artifact.version else ""
            say(f"{st}: synced v{v['version']}{north_v} (store_ref {accepted_artifact.store_ref})"
                + (" - already known to north" if accepted_artifact.duplicate else "")
                + (f" - {queued_events} event(s) queued for later" if queued_events else ""))
        else:
            results.append(_result(st, v["version"], False, queued=True, reason="unavailable",
                                   message=f"not delivered ({why}); events queued and will be sent on a later sync",
                                   queued_events=queued_events))
            say(f"{st} v{v['version']}: queued, not synced yet; /sync {st} tries again.")
    if reached and not offline:
        report_sync_status(transport, cfg, say)
    return results


def _short(digest: Optional[str]) -> str:
    return (digest or "none")[:12]


def _cause_text(c: dict) -> str:
    """One out-of-sync cause of north's sync-status, in words."""
    name = c.get("cause", "?")
    if name == "upstream_newer":
        return (f"upstream_newer (based_on {c.get('upstream_stage')} {_short(c.get('based_on_digest'))} != "
                f"latest v{c.get('latest_version')} {_short(c.get('latest_digest'))})")
    if name == "upstream_out_of_sync":
        return f"upstream_out_of_sync ({c.get('upstream_stage')} is out of sync)"
    if name == "review_not_latest":
        return f"review_not_latest (a {c.get('latest_run_kind')} run came after the last review; run /review)"
    if name == "review_stale":
        return (f"review_stale (review {_short(c.get('artifact_digest'))} != "
                f"version digest {_short(c.get('digest'))})")
    if name == "target_moved":
        return f"target_moved ({_short(c.get('target_sha'))} -> {_short(c.get('current_target_sha'))})"
    if name == "code_changed":
        return f"code_changed (synced {_short(c.get('branch_sha'))}, branch head {_short(c.get('pr_head_sha'))})"
    return str(name)


def report_sync_status(transport: Transport, cfg: Config, say: Callable[[str], object] = print) -> Optional[dict]:
    """Show north's derived view (GET .../sync-status): one line per stage that is not
    ready, with every cause. Never raises; says nothing if north cannot be read."""
    try:
        status = transport.get_sync_status(cfg.execution_id)
    except (TransportError, OSError):
        return None
    if not isinstance(status, dict) or not isinstance(status.get("stages"), list):
        return None
    if status.get("ready"):
        say("north: all stages ready")
        return status
    for row in status["stages"]:
        if not isinstance(row, dict) or row.get("state") == "ready":
            continue
        version = f" v{row['version']}" if row.get("version") else ""
        causes = [_cause_text(c) for c in row.get("causes") or [] if isinstance(c, dict)]
        say(f"north: {row.get('stage')}{version} {row.get('state')}" + (f" - {'; '.join(causes)}" if causes else ""))
    return status


def restore(store: VersionStore, transport: Transport, cfg: Config, say: Callable[[str], object] = print) -> List[dict]:
    """Startup restore (§3.5 step 5): fetch the latest files of every stage and
    write them locally, marked synced. TransportError and RestoreError propagate
    so the caller decides whether a failed restore is fatal."""
    payload = transport.get_files(cfg.execution_id)
    results = store.restore(payload)
    for r in results:
        say(f"restore: {r['stage']} v{r['version']} " + ("restored" if r["restored"] else f"kept local ({r['reason']})"))
    return results
