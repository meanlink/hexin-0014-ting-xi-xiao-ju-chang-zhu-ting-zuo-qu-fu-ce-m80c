import numpy as np
from sklearn.decomposition import PCA
from sklearn.preprocessing import RobustScaler

from domain.profile_data import BANDS


def matrix(rows):
    return np.asarray([[row[band] for band in BANDS] for row in rows], dtype=float)


def reconstruction(scaled, reducer):
    coordinates = reducer.transform(scaled)
    residual = np.sqrt(np.mean((scaled - reducer.inverse_transform(coordinates)) ** 2, axis=1))
    return coordinates, residual


def fit(references):
    scaler = RobustScaler(quantile_range=(25, 75))
    scaled = scaler.fit_transform(matrix(references))
    reducer = PCA(n_components=2, svd_solver="full").fit(scaled)
    _, residual = reconstruction(scaled, reducer)
    return scaler, reducer, float(np.quantile(residual, 0.95) + 0.35)
