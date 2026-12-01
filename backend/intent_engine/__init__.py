"""Intent Translation Module.

Turns natural-language network requests into validated, structured
Segment Routing policies. The package is split into small services:

- ``topology``     routers and links read from ``topology.clab.yml``
- ``units``        unit and number normalisation
- ``entities``     router, waypoint and application extraction
- ``constraints``  latency / bandwidth / jitter / loss / utilisation limits
- ``classifier``   objectives, intent category, priority and conflicts
- ``validator``    validation report and feasibility checks
- ``parser``       orchestrates the pipeline and splits multi-request input
- ``policy``       structured JSON policy generation
- ``repository``   SQLite persistence for intents, policies and events
- ``service``      application service used by the API layer
- ``api``          FastAPI router factory
"""



