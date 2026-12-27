# Documentation

| Document | What it covers |
|---|---|
| [isp-design.md](isp-design.md) | Design of the 22-router ISP backbone lab |
| [enterprise-design.md](enterprise-design.md) | Design of the 10-router enterprise lab |
| [mpls-kernel.md](mpls-kernel.md) | WSL kernel with MPLS, needed for real SR-MPLS labels |
| [worst-case-scenarios.md](worst-case-scenarios.md) | Every failure case handled, and the test for each |
| [screenshots/](screenshots) | The Live Demo, step by step |

Documentation kept next to the code:

| Document | What it covers |
|---|---|
| [Backend](../backend/README.md) | Running the API |
| [Intent engine](../backend/intent_engine/README.md) | Intent translation, policies and endpoints |
| [Link failure forecaster](../backend/intent_engine/ml/FORECAST.md) | Model design, with its [evaluation](../backend/intent_engine/ml/FORECAST_EVALUATION.md) |
| [SLA-breach risk](../backend/intent_engine/ml/SLA_RISK.md) | Assurance models and their results |
| [Congestion models](../ml/README.md) | Data, training and evaluation |
| [Enterprise addressing](../configs/ADDRESSING.md) | IP plan of the enterprise lab |
| [Failover lab](../tools/failover-lab/README.md) | How recovery times were measured |
