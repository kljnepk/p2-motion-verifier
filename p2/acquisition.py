"""Optional offline conversion of calibrated three-phase currents and local rotor angle."""
import numpy as np

from .schema import Invalid, array


def torque_current(phase_abc, electrical_angle_rad):
    """Amplitude-invariant Park q axis, ia/ib/ic in A, electrical radians, positive abc."""
    raw = np.asarray(phase_abc)
    if raw.ndim != 2 or raw.shape[1] != 3 or raw.shape[0] < 1:
        raise Invalid("expected a sample-by-three phase-current matrix")
    phases = array(raw, raw.shape, "phase currents")
    angle = array(electrical_angle_rad, (len(raw),), "local rotor angle")
    offsets = np.array([0., -2*np.pi/3, 2*np.pi/3])
    with np.errstate(over="raise", invalid="raise"):
        out = (-2/3) * np.sum(phases * np.sin(angle[:, None] + offsets), axis=1)
    return out
