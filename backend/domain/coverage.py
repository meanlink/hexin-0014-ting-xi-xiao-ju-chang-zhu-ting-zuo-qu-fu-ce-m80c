from domain.profile_data import BANDS

MIN_FIELD = -9.0
MAX_NOISE = -30.0


def grade(spot, coordinates, residual, threshold):
    review = []
    if min(spot[band] for band in BANDS) < MIN_FIELD:
        review.append("weak_field")
    if spot["noise"] > MAX_NOISE:
        review.append("high_noise")
    if residual > threshold:
        review.append("spectral_shift")
    return {
        "zone": spot["zone"],
        "reading_id": spot["id"],
        "disposition": "retest" if review else "assignable",
        "components": [round(float(value), 4) for value in coordinates],
        "reconstruction_error": round(float(residual), 4),
        "reasons": review,
    }
