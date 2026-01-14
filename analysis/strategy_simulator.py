def simulate_future(
    current_lap_time,
    degradation,
    laps_remaining,
    pit_loss,
    tyre_bonus,
    max_lookahead=25,
    decay_laps=15,
    warmup_penalty_laps=2,
    warmup_loss=0.8
):
    if laps_remaining <= 0:
        return 0.0, pit_loss

    effective_laps = min(laps_remaining, max_lookahead)

    # Stay out
    stay = sum(
        current_lap_time + degradation * i
        for i in range(effective_laps)
    )

    # Pit now with warm-up + tyre decay
    pit_laps = []
    for i in range(effective_laps):
        decay = max(0.0, 1 - i / decay_laps)
        lap_time = current_lap_time - tyre_bonus * decay + degradation * i

        if i < warmup_penalty_laps:
            lap_time += warmup_loss

        pit_laps.append(lap_time)

    pit = pit_loss + sum(pit_laps)

    return stay, pit