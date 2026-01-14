def decision_confidence(stay, pit, laps_remaining):
    if laps_remaining <= 0:
        return "NO ACTION"

    delta = stay - pit

    if delta > 5:
        return "STRONG PIT"
    elif delta > 1:
        return "PIT"
    elif delta > -1:
        return "MARGINAL"
    else:
        return "STAY"