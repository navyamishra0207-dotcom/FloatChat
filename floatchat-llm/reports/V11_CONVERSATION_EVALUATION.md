# Conversation Evaluation

529 turns, 440 distinct question strings. Median 0.47 s, maximum 4.27 s. 0 recorded Gemini attempts.

{'concept': 35, 'science': 60, 'numeric': 50, 'mixed': 35, 'typo': 35, 'range': 35, 'statistics': 30, 'ambiguous': 25, 'premise': 25, 'unsupported': 25, 'comparison': 45, 'graph': 30, 'followup': 99}

8 flagged turns. {'missing scientific evidence': 8}

45 multi-turn development conversations including six of 12 turns. Graph checks compare every output identifier and request count. Long conversations include a return to an earlier comparison and undo. Some follow-up wording repeats across different contexts. A nonempty result alone does not prove correct context. See [individual checks](V11_checks_development.json).
