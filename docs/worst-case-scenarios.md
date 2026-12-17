# Worst-case scenarios and how TE-SR handles them

Rule zero: **packets never wait for a person or for the controller.** Forwarding state lives on the routers
(IS-IS routes, installed policy rules), so the controller can be slow, blind or dead and traffic still moves.
The controller only makes things better; it must never be the reason traffic stops.

Layers, fastest first:

| Layer | Who acts | How fast | Needs the controller? |
|---|---|---|---|
| BFD + IS-IS fast SPF | every router | 0.3–0.5 s (measured) | no |
| TI-LFA backup paths (SR-MPLS mode, MPLS kernel) | every router | 10–30 ms on a link cut (measured) | no |
| Fail-open pinned routes (`ignore_routes_with_linkdown`) | every router | 10–20 ms on a link cut (measured) | no |
| Loop guard / fail-open policy rules | every router | ~0.2 s (measured) | no |
| Fallback order (walk down / climb back up) | controller | next assurance cycle (10–45 s) | yes |
| Administrator | person | whenever they answer | only for *new* intents, with a timeout |

## Scenarios

Tests live in `backend/tests/test_fallback.py` unless noted. Lab numbers come from `tools/failover-lab`.

| # | Worst case | What happens | Test |
|---|---|---|---|
| 1 | **Live intent can't be met and the admin is unavailable** | The controller walks the intent's *approved* fallback order on its own (e.g. "latency ≤ 5 ms" → "any path ≤ 8 ms" → closest path → plain IS-IS), marks the intent DEGRADED and raises an ALERT. Nobody is asked. Without an approved order the default is "as requested → closest path" (the Dec 3 behaviour). | `test_live_flow_steps_down_the_approved_order_without_asking`, `test_unapproved_draft_is_not_in_force` |
| 2 | **The intent becomes achievable again** | It climbs back up step by step, and back to the original intent after `recovery_checks` confirmations (default 1; the assurance cool-down already spaces checks 45 s apart). | `test_climbs_back_up_when_a_better_step_returns`, `test_recovery_needs_the_configured_confirmations` |
| 3 | **Admin wants a different step** | Override pins a step; automatic moves pause until "Resume automatic". If the pinned step stops working, the controller still moves (packets first). | `test_admin_override_pins_a_step_and_can_resume` |
| 4 | **New intent can't be met** | It opens a decision with a deadline (default 5 min). Its traffic keeps flowing on IS-IS meanwhile. On timeout the safe default applies: with an approved order, its first achievable step; without one, stay on IS-IS. A compliant path appearing withdraws the question. | `test_new_intent_asks_and_nothing_moves_until_answered`, `test_unanswered_decision_times_out_to_the_approved_safe_default`, `test_timeout_without_an_approved_order_leaves_traffic_on_isis`, `test_decision_is_withdrawn_when_a_compliant_path_appears` |
| 5 | **Controller/backend crashes** | Installed policy rules and IS-IS keep forwarding on the routers. On restart, `reconcile()` re-installs missing rules and removes orphans (existing), and decision deadlines are read from the database, so a pending decision neither gets lost nor extended. | `test_decision_deadline_survives_a_controller_restart`; `test_reconcile_reinstalls_and_removes_orphans` (test_workflow.py) |
| 6 | **A link on a pinned path fails while the controller is down** | *Found while testing this work:* the downstream router's policy route disappears with the link, it falls back to IS-IS, IS-IS points back upstream, and the upstream policy sends it down again: a permanent loop. Fix: every hop now also installs a **loop guard** (`ip rule from S to D iif <next-hop interface> lookup main`), so traffic bounced back by the next hop is handed to IS-IS. Measured: permanent loop → ~0.18 s loss. | `test_every_hop_gets_a_loop_guard` (test_workflow.py); `tools/failover-lab/policy2.sh` |
| 7 | **Silent link failure** (interfaces stay up, packets dropped) | BFD (300 ms × 3; 100 ms × 3 with `BFD_INTERVAL_MS=100` on a dedicated host) on every IS-IS link brings the adjacency down in ~0.9 s, IETF SPF back-off recomputes within ~50 ms. Measured: ~29.6 s → 0.29–0.49 s at 100 ms × 3 (~0.9–1.1 s expected at 300 ms × 3). | `tools/failover-lab/fail.sh`; configs from `configs/isp/gen_isp.py` (checked with `vtysh -C` on every router) |
| 8 | **Several links/nodes fail at once** | Candidates with a down link are hard-excluded; the controller skips straight to the first step that still works. | `test_two_failures_at_once_skip_to_the_first_working_step` |
| 9 | **No path at all (even best effort fails)** | A policy pinned to a broken path black-holes traffic, so it is **withdrawn** (even without an approved order): IS-IS reroutes around the failures by itself, or reports the destination unreachable if the network is partitioned. A periodic check (every 45 s, `FALLBACK_IGP_RECHECK_S`) restores the policy when paths return. | `test_every_path_broken_withdraws_to_isis_instead_of_blackholing`, `test_igp_step_in_the_order` |
| 10 | **Controller can't see the network** (most routers unreadable, docker/SSH down) | Telemetry marks the sample *untrusted* when fewer than half the routers can be read (`TELEMETRY_MIN_READABLE_SHARE`). Links whose two ends are both unreadable become UNKNOWN, not DOWN. While untrusted, the controller changes nothing (FROZEN), alerts once, and resumes when it can see again. | `test_untrusted_telemetry_freezes_the_last_good_state`, `test_unreadable_routers_make_links_unknown_not_down`, `test_assurance_does_nothing_while_blind` |
| 11 | **Stale or wrong telemetry** | Samples older than 60 s (`TELEMETRY_STALE_AFTER_S`) are untrusted. A link reading over 120 % of its capacity is treated as a bad counter and ignored (recorded under `anomalies`). | `test_telemetry_trust_rules`, `test_implausible_counters_are_ignored` |
| 12 | **Deployment fails partway** (a router rejects a command or is unreachable) | The deployer rolls back every entry it just added. The previous policy was never touched (make-before-break), so it keeps carrying traffic and the intent keeps its record (`last_failed_attempt` notes the failure). | `test_partial_install_is_rolled_back_and_old_path_kept`, `test_rolled_back_deploy_keeps_the_previous_record` |
| 13 | **A fallback step's install fails** | The controller excludes that path and tries the next step. It withdraws to IS-IS only if the current path is broken; a still-working path beats a withdraw caused by install trouble. | `test_failed_fallback_install_tries_the_next_step`, `test_failed_install_on_a_broken_path_ends_on_isis` |
| 14 | **Paths flap back and forth** | Hysteresis (existing: 2 VIOLATED / 3 AT_RISK samples, 45 s cool-down, +20 score margin, 10-point best-effort margin) plus new flap dampening: after 3 automatic moves in 10 min, voluntary moves (stepping up, slightly better paths) are held for 5 min. Forced moves (current path broken) are never held. | `test_flap_dampening_holds_voluntary_moves_but_not_forced_ones`; `test_reevaluation_hysteresis` (test_workflow.py) |
| 15 | **A link cut on the first hop of a pinned intent** (carrier lost, controller up or down) | *Found Dec 13:* the head end's policy-table route names one interface and has no backup, and the kernel keeps using a route whose link only lost carrier, so the intent's traffic was black-holed until the controller rerouted it (37 s seen on C6). TI-LFA did not help: it only protects IS-IS routes. Fix: every router sets `net.ipv4.conf.all.ignore_routes_with_linkdown=1`, so the dead route is skipped, the policy table has no match and the packet falls through to the main table, which TI-LFA has already repaired. The controller then re-steers as before. Measured on the ISP lab (A8 cut at the far end): ~6 s black hole for the whole cut → 10–20 ms. | `tools/failover-lab/isp-ti-lfa.sh pinned`; configs from `configs/isp/gen_isp.py` |
| 16 | **Assurance history while the controller is blind or down** | SLA reports never count missing time as compliant. A blind cycle (#10) is stored as UNKNOWN with the reason ("controller blind: ..."); time when the controller was not running at all is a gap. Both show as *no data* on the timeline and lower the coverage figure, not the compliance figure. A reroute that does not help within 3 cycles is marked NOT_EFFECTIVE, and the normal re-evaluation (hysteresis, fallback order, #1 and #9) keeps acting on it. | `test_gaps_are_no_data_not_compliance`, `test_blind_cycles_are_no_data_with_a_reason`, `test_move_effectiveness` (test_sla.py) |

## Known limits

* **Sub-50 ms protection needs SR-MPLS.** On the stock WSL kernel (no `CONFIG_MPLS_ROUTING`) there are no TI-LFA
  backups, so failover is BFD detection + SPF (~0.3–0.5 s). With `SR_MPLS=1` on the custom MPLS kernel, TI-LFA
  (link protection) covers ~85 % of prefixes on a core router. Measured Dec 13 on the ISP lab, C6 cut under 10 ms
  pings PE1 → P5: 10–30 ms lost with TI-LFA, 200–250 ms without (`tools/failover-lab/isp-ti-lfa.sh cut`).
  Linux has no pre-installed backup next hops, so isisd/zebra switch to the computed backup when the adjacency
  drops; a second 10–20 ms blip ~0.2 s later is IS-IS moving from the backup to the new best path.
* **Silent failure on a pinned path while the controller is down** is not caught by the routers: policy routes
  only stop being used when the link loses carrier (#15). BFD takes the IS-IS adjacency down in ~0.9 s, but the
  pinned route stays. With the controller up, assurance catches it within two cycles (~20 s) and the fallback
  order moves the flow. Closing this needs the head end to steer into a TI-LFA-protected SR policy (FRR pathd
  with BGP colour) instead of a pinned `encap mpls` route.
* Tunables: `FALLBACK_FLAP_MAX_MOVES`, `FALLBACK_FLAP_WINDOW_S`, `FALLBACK_HOLD_DOWN_S`, `FALLBACK_STEP_UP_DWELL_S`,
  `FALLBACK_IGP_RECHECK_S`, `TELEMETRY_MIN_READABLE_SHARE`, `TELEMETRY_STALE_AFTER_S`, `BFD_INTERVAL_MS`, `BFD_MULT`,
  `FAST_CONVERGENCE=0` (generate the old IS-IS configs).

## API

* `GET /api/intents/{id}/fallback` – order in force, suggestion, which steps are achievable now, live state, open decision
* `PUT /api/intents/{id}/fallback` – `{steps, approve, approved_by, decision_timeout_s, safe_default: fallback|igp, recovery_checks}`
* `POST /api/intents/{id}/fallback/override` – `{step}` pins a step; `{step: null}` resumes automatic
* `POST /api/intents/{id}/decision` – `{step}` answers a new intent's open decision; `{step: null}` keeps it on IS-IS

Step kinds: `primary` (always first), `relax` (`constraints` replace limits; `null` drops one), `best_effort`
(closest path, never a broken one), `igp` (withdraw the policy; must be last).
