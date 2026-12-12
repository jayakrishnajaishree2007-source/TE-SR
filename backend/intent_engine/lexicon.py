"""Vocabulary used by the intent parser.

Everything the parser recognises is listed here so it can be reviewed and
extended without touching the extraction logic.
"""

from __future__ import annotations

# --------------------------------------------------------------------------
# Applications / traffic types
# --------------------------------------------------------------------------
# key -> (display name, traffic class, keyword patterns, implied objectives, default priority)
APPLICATIONS = {
    "VOICE": {
        "label": "Voice / VoIP",
        "traffic_class": "REAL_TIME",
        "patterns": [r"voice", r"voip", r"sip", r"phone calls?", r"telephony", r"calls?"],
        "implied_objectives": ["MINIMIZE_LATENCY", "MINIMIZE_JITTER", "MINIMIZE_PACKET_LOSS"],
        "default_priority": "HIGH",
    },
    "VIDEO_CONFERENCING": {
        "label": "Video conferencing",
        "traffic_class": "INTERACTIVE",
        "patterns": [r"video ?conferenc\w*", r"video calls?", r"zoom", r"webex", r"ms teams", r"microsoft teams",
                     r"teams meetings?", r"telepresence", r"video meetings?"],
        "implied_objectives": ["MINIMIZE_LATENCY", "MINIMIZE_JITTER"],
        "default_priority": "HIGH",
    },
    "VIDEO_STREAMING": {
        "label": "Video streaming",
        "traffic_class": "STREAMING",
        "patterns": [r"video stream\w*", r"streaming", r"iptv", r"live video", r"netflix", r"youtube",
                     r"video on demand", r"vod", r"4k video", r"video"],
        "implied_objectives": ["MAXIMIZE_BANDWIDTH", "MINIMIZE_JITTER"],
        "default_priority": "MEDIUM",
    },
    "GAMING": {
        "label": "Online gaming",
        "traffic_class": "INTERACTIVE",
        "patterns": [r"gaming", r"online games?", r"game traffic", r"esports?"],
        "implied_objectives": ["MINIMIZE_LATENCY", "MINIMIZE_JITTER"],
        "default_priority": "MEDIUM",
    },
    "TRANSACTIONAL": {
        "label": "Transactional / financial",
        "traffic_class": "TRANSACTIONAL",
        "patterns": [r"financ\w*", r"trading", r"transactions?", r"payments?", r"banking", r"database",
                     r"db traffic", r"erp", r"sql", r"accounting", r"billing", r"point[- ]of[- ]sale"],
        "implied_objectives": ["MINIMIZE_LATENCY", "MINIMIZE_PACKET_LOSS"],
        "default_priority": "HIGH",
    },
    "BUSINESS_CRITICAL": {
        "label": "Business-critical applications",
        "traffic_class": "TRANSACTIONAL",
        "patterns": [r"business[- ]critical", r"mission[- ]critical (?:apps?|applications?|traffic|services?)",
                     r"line[- ]of[- ]business", r"enterprise (?:apps?|applications?)", r"crm", r"sap"],
        "implied_objectives": ["MINIMIZE_PACKET_LOSS", "MINIMIZE_LATENCY"],
        "default_priority": "HIGH",
    },
    "BULK_DATA": {
        "label": "Bulk data / backup",
        "traffic_class": "BULK",
        "patterns": [r"backups?", r"replication", r"bulk", r"file transfers?", r"ftp", r"data sync\w*",
                     r"large transfers?", r"data migration", r"big data", r"dataset transfers?", r"archiv\w*"],
        "implied_objectives": ["MAXIMIZE_BANDWIDTH"],
        "default_priority": "LOW",
    },
    "WEB": {
        "label": "Web / HTTP",
        "traffic_class": "BEST_EFFORT",
        "patterns": [r"web traffic", r"http", r"https", r"browsing", r"web"],
        "implied_objectives": [],
        "default_priority": "MEDIUM",
    },
    "IOT": {
        "label": "IoT / sensor telemetry",
        "traffic_class": "BEST_EFFORT",
        "patterns": [r"iot", r"sensors?", r"scada", r"telemetry data"],
        "implied_objectives": ["MINIMIZE_PACKET_LOSS"],
        "default_priority": "MEDIUM",
    },
    "CONTROL_PLANE": {
        "label": "Network control / management",
        "traffic_class": "NETWORK_CONTROL",
        "patterns": [r"control plane", r"management traffic", r"signall?ing", r"oam", r"snmp", r"ssh"],
        "implied_objectives": ["MINIMIZE_PACKET_LOSS"],
        "default_priority": "HIGH",
    },
}

# --------------------------------------------------------------------------
# Objectives
# --------------------------------------------------------------------------
# Canonical objective -> keyword patterns that state it explicitly.
OBJECTIVES = {
    "MINIMIZE_LATENCY": {
        "label": "Minimise latency",
        "patterns": [r"low(?:est)?[- ]latency", r"minimi[sz]e (?:the )?(?:latency|delay)", r"reduce (?:the )?(?:latency|delay)",
                     r"low(?:est)? delay", r"fast(?:est)? (?:path|route)", r"quickest", r"shortest path", r"fewest hops",
                     r"minimum (?:latency|delay)", r"latency[- ]sensitive", r"delay[- ]sensitive", r"real[- ]time",
                     r"fast(?:er)? response", r"responsive",
                     # "should not have high latency", "avoid long delays"
                     r"(?:not|no|never|without|avoid(?:ing)?|prevent(?:ing)?|minimal)\s+(?:\w+\s+){0,2}?(?:high|excessive|large|big|long)\s+(?:latency|delays?|lag)", r"avoid(?:ing)? (?:latency|delays?|lag)",
                     r"no lag", r"low lag"],
    },
    "MAXIMIZE_BANDWIDTH": {
        "label": "Maximise bandwidth",
        "patterns": [r"high(?:est)?[- ]bandwidth", r"maximi[sz]e (?:the )?(?:bandwidth|throughput)", r"more bandwidth",
                     r"high(?:est)? throughput", r"max(?:imum)? throughput", r"wide(?:st)? pipe", r"bandwidth[- ]intensive",
                     r"bandwidth[- ]hungry", r"high[- ]capacity", r"fat pipe",
                     r"(?:not|no|never|without|avoid(?:ing)?|prevent(?:ing)?|minimal)\s+(?:\w+\s+){0,2}?(?:low|limited|little|insufficient)\s+(?:bandwidth|throughput)"],
    },
    "MINIMIZE_PACKET_LOSS": {
        "label": "Minimise packet loss",
        "patterns": [r"low(?:est)? (?:packet )?loss", r"minimi[sz]e (?:packet )?loss", r"zero (?:packet )?loss",
                     r"no (?:packet )?loss", r"lossless", r"reliab\w+", r"no drops?", r"avoid (?:packet )?drops?",
                     r"without (?:packet )?loss", r"loss[- ]sensitive",
                     r"(?:not|no|never|without|avoid(?:ing)?|prevent(?:ing)?|minimal)\s+(?:\w+\s+){0,2}?(?:high|excessive|much)\s+(?:packet )?loss"],
    },
    "MINIMIZE_JITTER": {
        "label": "Minimise jitter",
        "patterns": [r"low(?:est)? jitter", r"minimi[sz]e (?:the )?jitter", r"reduce (?:the )?jitter", r"stable delay",
                     r"consistent (?:latency|delay)", r"jitter[- ]sensitive", r"smooth playback",
                     r"(?:not|no|never|without|avoid(?:ing)?|prevent(?:ing)?|minimal)\s+(?:\w+\s+){0,2}?(?:high|excessive|large)\s+jitter"],
    },
    "AVOID_CONGESTION": {
        "label": "Avoid congestion",
        "patterns": [r"avoid(?:ing)? congest\w*", r"congestion[- ]free", r"uncongested", r"bypass(?:ing)? congest\w*",
                     r"away from congest\w*", r"around congest\w*", r"steer clear of congest\w*", r"prevent congest\w*",
                     r"least[- ](?:loaded|congested|utili[sz]ed)", r"avoid (?:busy|hot|overloaded) links?",
                     # "avoid highly utilized links", "stay off busy paths", "avoid high link utilisation"
                     r"(?:avoid(?:ing)?|bypass(?:ing)?|steer clear of|stay(?:ing)? (?:away from|off)|away from|around|skip(?:ping)?|"
                     r"not (?:use|on|over))\s+(?:the\s+|any\s+)?(?:(?:highly|heavily|over|very)[- ]?)?"
                     r"(?:utili[sz]ed|loaded|used|congested|busy|hot|overloaded|saturated|crowded)\s+(?:links?|paths?|routes?|interfaces?)",
                     r"avoid(?:ing)? (?:high|heavy) (?:link )?(?:utili[sz]ation|load|usage)",
                     r"(?:low|lowest|least|minimal) (?:link )?(?:utili[sz]ation|load)", r"lightly (?:loaded|used|utili[sz]ed)",
                     r"least[- ]busy",
                     r"congest\w*"],
    },
    "LOAD_BALANCE": {
        "label": "Balance load",
        "patterns": [r"load[- ]balanc\w*", r"balance (?:the )?(?:load|traffic)", r"spread (?:the )?(?:load|traffic)",
                     r"distribute (?:the )?(?:load|traffic)", r"even(?:ly)? distribut\w*"],
    },
}

# Canonical objective -> existing backend intent category (INTENTS in main.py).
OBJECTIVE_TO_CATEGORY = {
    "MINIMIZE_LATENCY": "LOW_LATENCY",
    "MINIMIZE_JITTER": "LOW_LATENCY",
    "MAXIMIZE_BANDWIDTH": "HIGH_BANDWIDTH",
    "MINIMIZE_PACKET_LOSS": "LOW_PACKET_LOSS",
    "AVOID_CONGESTION": "AVOID_CONGESTION",
    "LOAD_BALANCE": "AVOID_CONGESTION",
}
FALLBACK_CATEGORY = "BALANCED_QOS"

# Constraint metric -> objective it implies.
CONSTRAINT_TO_OBJECTIVE = {
    "latency": "MINIMIZE_LATENCY",
    "jitter": "MINIMIZE_JITTER",
    "bandwidth": "MAXIMIZE_BANDWIDTH",
    "packet_loss": "MINIMIZE_PACKET_LOSS",
    "utilization": "AVOID_CONGESTION",
}

# Objective pairs that pull path selection in different directions.
OBJECTIVE_TRADE_OFFS = [
    ("MINIMIZE_LATENCY", "LOAD_BALANCE",
     "Lowest latency favours the single shortest path, while load balancing spreads traffic over longer paths."),
    ("MINIMIZE_LATENCY", "AVOID_CONGESTION",
     "The shortest path may be the congested one; avoiding congestion can add hops and latency."),
    ("MAXIMIZE_BANDWIDTH", "MINIMIZE_LATENCY",
     "The widest path is not always the shortest; the policy may have to trade hops for capacity."),
]

# --------------------------------------------------------------------------
# Constraint metrics
# --------------------------------------------------------------------------
METRICS = {
    "latency": [r"end[- ]to[- ]end (?:latency|delay)", r"latency", r"delay", r"rtt", r"round[- ]trip(?: time)?",
                r"response time", r"one[- ]way delay"],
    "jitter": [r"jitter", r"delay variation", r"pdv", r"latency variation"],
    "bandwidth": [r"bandwidth", r"throughput", r"capacity", r"bit ?rate", r"speed", r"data rate", r"rate"],
    "packet_loss": [r"packet[- ]loss(?: rate)?", r"loss rate", r"drop rate", r"packet drops?", r"loss", r"drops?"],
    "utilization": [r"link utili[sz]ation", r"utili[sz]ation", r"link load", r"link usage", r"load", r"usage",
                    r"occupancy"],
}

# Direction words. "max" = value must not exceed; "min" = value must reach.
COMPARATORS_MAX = [r"<=", r"=<", r"<", r"≤", r"under", r"below", r"less than", r"lower than", r"at most", r"no more than",
                   r"not more than", r"no greater than", r"no higher than", r"not above", r"not exceed(?:ing)?",
                   r"not to exceed", r"never exceed(?:ing)?", r"don'?t exceed", r"does ?n[o']t exceed", r"without exceeding",
                   r"max(?:imum)?(?: of)?", r"up to", r"within", r"capped at", r"limit(?:ed)? to", r"cap(?:ped)? at",
                   r"under the", r"beneath", r"smaller than", r"shorter than", r"keep(?:ing)? (?:it )?(?:under|below)",
                   r"limit(?:ed)?", r"cap(?:ped)?", r"throttle(?:d)?(?: to)?"]
COMPARATORS_MIN = [r">=", r"=>", r">", r"≥", r"over", r"above", r"more than", r"greater than", r"higher than", r"at least",
                   r"no less than", r"not less than", r"min(?:imum)?(?: of)?", r"exceed(?:ing|s)?", r"guarantee(?:d)?(?: of)?",
                   r"reserve(?:d)?", r"no lower than", r"not below", r"not under", r"bigger than", r"larger than"]
COMPARATORS_EQ = [r"=", r"of", r"at", r"equal to", r"exactly", r"around", r"about", r"approximately", r"~"]

# Default direction when a value is given without a comparator.
DEFAULT_DIRECTION = {
    "latency": "max",
    "jitter": "max",
    "bandwidth": "min",
    "packet_loss": "max",
    "utilization": "max",
}

# --------------------------------------------------------------------------
# Priority
# --------------------------------------------------------------------------
PRIORITY_LEVELS = {"CRITICAL": 1, "HIGH": 2, "MEDIUM": 3, "LOW": 4}
PRIORITY_KEYWORDS = {
    "CRITICAL": [r"critical", r"mission[- ]critical", r"emergency", r"urgent(?:ly)?", r"top priority", r"highest priority",
                 r"priority 1", r"p1", r"life[- ]safety"],
    "HIGH": [r"high[- ]priority", r"important", r"priority 2", r"p2", r"premium", r"gold"],
    "MEDIUM": [r"medium[- ]priority", r"normal priority", r"standard priority", r"priority 3", r"p3", r"silver"],
    "LOW": [r"low[- ]priority", r"best[- ]effort", r"background", r"non[- ]critical", r"not urgent", r"priority 4",
            r"p4", r"bronze", r"whenever possible"],
}

# "Prioritise X" asks for preference without naming a level; it means HIGH unless a level is also stated.
PRIORITY_VERBS = [r"prioriti[sz]e[ds]?", r"prioriti[sz]ing", r"give (?:it )?priority"]

# --------------------------------------------------------------------------
# Router references and path hints
# --------------------------------------------------------------------------
SOURCE_CUES = [r"from", r"source(?: router| node)?(?: is| =|:)?", r"src(?:=|:)?", r"originating (?:at|from)",
               r"starting (?:at|from)", r"ingress(?: at| router| node)?(?: is|:)?", r"leaving", r"sent by",
               r"out of", r"originates (?:at|from)"]
DEST_CUES = [r"to", r"towards?", r"destin(?:ed|ation)(?: router| node)?(?: for| is| =|:| to)?", r"dst(?:=|:)?",
             r"reach(?:ing)?", r"ending at", r"terminating at", r"egress(?: at| router| node)?(?: is|:)?",
             r"arriving at", r"bound for", r"heading to", r"into"]
WAYPOINT_CUES = [r"via", r"through", r"thru", r"passing through", r"traversing", r"by way of", r"transit(?:ing)?"]
EXCLUDE_CUES = [r"avoid(?:ing)?", r"bypass(?:ing)?", r"exclud(?:e|ing)", r"not (?:via|through)", r"never (?:via|through|use)",
                r"skip(?:ping)?", r"except", r"without (?:using|going through|touching)", r"stay(?:ing)? away from",
                r"steer(?:ing)? (?:clear of|around|away from)", r"route around", r"around", r"don'?t use", r"do not use",
                r"off", r"away from", r"out of the path of",
                # "doesn't go through R2", "must not use R4", "should never pass via R5"
                r"(?:doesn[’']?t|does not|don[’']?t|do not|must not|mustn[’']?t|should not|shouldn[’']?t|cannot|can[’']?t|"
                r"won[’']?t|will not|never|not)(?: (?:ever|be))?(?: (?:go|goes|going|pass|passes|passing|routed?|run|travel|transit|"
                r"traverse|cross|use|touch|hit))?(?: (?:through|via|thru|over|across))?"]

# --------------------------------------------------------------------------
# Requests the module cannot turn into a path policy
# --------------------------------------------------------------------------
UNSUPPORTED_OPERATIONS = {
    "SECURITY_POLICY": [r"encrypt\w*", r"firewall", r"\bacl\b", r"ipsec", r"block (?:all )?traffic", r"deny traffic",
                        r"drop all", r"quarantine",
                        r"(?:create|build|set ?up|configure|establish|add|deploy)\s+(?:an?\s+|the\s+|new\s+)*(?:\w+\s+)?vpn\b"],
    "ADDRESSING": [r"\bnat\b", r"assign (?:an )?ip", r"dhcp", r"ip address(?:es)? (?:to|for)", r"subnet(?:ting)? (?:for|of)"],
    "DEVICE_MANAGEMENT": [r"reboot", r"restart (?:the )?router", r"shut ?down", r"power (?:off|on)", r"upgrade (?:the )?firmware",
                          r"install", r"delete (?:the )?router", r"add (?:a )?(?:new )?router"],
    "PROTOCOL_CONFIGURATION": [r"configure bgp", r"enable bgp", r"ospf", r"change (?:the )?(?:is-?is )?metric", r"set mtu",
                               r"vlan", r"spanning tree"],
    "MULTICAST": [r"multicast", r"broadcast to all"],
    "COST_ROUTING": [r"cheapest", r"lowest cost", r"monetary", r"dollars?", r"\$\d+"],
}

# Words for the metric behind each objective, and phrasings that dismiss it ("throughput is not important").
# Used to stop the trained model from reading a dismissed metric as a goal.
OBJECTIVE_METRIC_WORDS = {
    "MINIMIZE_LATENCY": r"(?:latency|delay|lag|response time|speed)",
    "MAXIMIZE_BANDWIDTH": r"(?:bandwidth|throughput|capacity)",
    "MINIMIZE_PACKET_LOSS": r"(?:packet loss|loss|drops?|reliability)",
    "MINIMIZE_JITTER": r"(?:jitter|delay variation)",
    "AVOID_CONGESTION": r"(?:congestion|utili[sz]ation|link load|load)",
    "LOAD_BALANCE": r"(?:load balancing|balancing)",
}
DISMISS_BEFORE = [r"ignore", r"ignoring", r"regardless of", r"don'?t care about", r"do not care about", r"not concerned (?:with|about)",
                  r"no need for", r"never mind(?: the)?", r"forget about"]
DISMISS_AFTER = [r"(?:is|are)?\s*(?:not|n'?t) (?:important|a concern|an issue|a priority|needed|critical)", r"(?:is|are)?\s*irrelevant",
                 r"(?:is|are)?\s*unimportant", r"does ?n[o']?t matter", r"do(?:es)? not matter", r"(?:is|are)? ?fine either way"]

NEGATIONS = [r"not", r"no", r"don'?t", r"do not", r"never", r"without", r"isn'?t", r"doesn'?t", r"does not", r"ignore",
             r"regardless of", r"don'?t care about", r"not concerned with"]
