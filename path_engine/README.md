# Path Engine (\path_engine/\)

This directory will compute optimal paths and apply Segment Routing policies based on predictive insights and intent constraints.

## Planned Architecture:
- \lgorithm/\: Path computation algorithms (e.g. Constrained Shortest Path First - CSPF).
- \sr_controller/\: Segment Routing execution module (SRv6 / SR-MPLS path instantiation into FRR routers).
- \alidation/\: Path constraint & SLA verification against predicted link congestion.
