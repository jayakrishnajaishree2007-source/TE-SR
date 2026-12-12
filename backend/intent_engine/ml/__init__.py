"""Trained objective classifier for the intent parser (offline, scikit-learn).

The rule-based lexicon stays the primary parser. The model only adds evidence for
objectives the rules missed, and everything still goes through the validator.
"""
