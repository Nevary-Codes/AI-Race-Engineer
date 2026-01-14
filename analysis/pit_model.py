def pit_loss_model(base_loss=22.0, traffic_penalty=0.0):
    return max(0.0, base_loss + traffic_penalty)