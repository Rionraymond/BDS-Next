"""Deterministic resource estimator for the exploratory polyphase FIR candidates."""
from __future__ import annotations

from dataclasses import dataclass

from fir_design import design_interpolator


@dataclass(frozen=True)
class FirCost:
    osr: int
    pcm_rate_hz: int
    channels: int
    tap_count: int
    coefficient_bytes_f64: int
    history_samples_per_channel: int
    macs_per_input_frame_per_channel: int
    macs_per_second: int
    output_samples_per_second: int
    group_delay_seconds: float
    output_frame_buffer_bytes_f64: int


def estimate_cost(osr: int, pcm_rate_hz: int, channels: int = 2) -> FirCost:
    """Estimate arithmetic and working-set costs; this is not a benchmark."""
    if osr not in (32, 64):
        raise ValueError("OSR must be 32 or 64")
    if not isinstance(pcm_rate_hz, int) or isinstance(pcm_rate_hz, bool) or pcm_rate_hz <= 0:
        raise ValueError("PCM rate must be a positive integer")
    if not isinstance(channels, int) or isinstance(channels, bool) or channels <= 0:
        raise ValueError("channel count must be a positive integer")

    candidate = design_interpolator(osr)
    tap_count = len(candidate.taps)
    phase_lengths = [(tap_count - p + osr - 1) // osr for p in range(osr)]
    history = max(phase_lengths) - 1
    delay_seconds = candidate.group_delay_output_samples / (osr * pcm_rate_hz)
    return FirCost(
        osr=osr,
        pcm_rate_hz=pcm_rate_hz,
        channels=channels,
        tap_count=tap_count,
        coefficient_bytes_f64=tap_count * 8,
        history_samples_per_channel=history,
        macs_per_input_frame_per_channel=tap_count,
        macs_per_second=tap_count * pcm_rate_hz * channels,
        output_samples_per_second=osr * pcm_rate_hz * channels,
        group_delay_seconds=delay_seconds,
        output_frame_buffer_bytes_f64=osr * 8 * channels,
    )


def format_report(osr: int, rates: tuple[int, ...], channels: int = 2) -> str:
    rows = [
        f"OSR{osr}: candidate FIR resource estimates ({channels} channel(s))",
        "PCM rate | taps | coeff KiB | history/ch | GMAC/s | delay ms",
    ]
    for rate in rates:
        c = estimate_cost(osr, rate, channels)
        rows.append(
            f"{rate:>9} | {c.tap_count:>4} | {c.coefficient_bytes_f64 / 1024:>9.2f} | "
            f"{c.history_samples_per_channel:>10} | {c.macs_per_second / 1e9:>7.4f} | "
            f"{c.group_delay_seconds * 1000:>8.4f}"
        )
    return "\n".join(rows)


if __name__ == "__main__":
    print(format_report(32, (44100, 48000, 88200, 96000)))
    print()
    print(format_report(64, (8000, 44100, 48000, 96000, 192000, 384000, 768000, 1536000)))
