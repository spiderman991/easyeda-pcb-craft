"""Screen one load's downward voltage budget. No board access or PDN simulation."""

import argparse
import json
import sys
from decimal import Decimal, DecimalException, localcontext


def amount(value):
    try:
        number = Decimal(value)
    except DecimalException as exc:
        raise argparse.ArgumentTypeError("expected a decimal number") from exc
    if not number.is_finite() or number < 0:
        raise argparse.ArgumentTypeError("expected a finite, non-negative number")
    if number and not -12 <= number.adjusted() <= 12:
        raise argparse.ArgumentTypeError("check units and exponent")
    if len(number.as_tuple().digits) > 16:
        raise argparse.ArgumentTypeError("use at most 16 significant digits")
    return number or Decimal(0)


def calculate(args):
    if args.allow_mv <= 0 or args.step_a <= 0:
        raise ValueError("allow-mv and step-a must be positive")
    if args.step_a > args.dc_a:
        raise ValueError("step-a exceeds final dc-a; only non-negative starting loads supported")
    if (args.hold_us is None) != (args.edge_mv is None):
        raise ValueError("specify both hold-us and edge-mv for a charge estimate")
    if args.hold_us is not None and args.hold_us <= 0:
        raise ValueError("hold-us must be positive")

    supply = args.dc_a * args.supply_mohm
    ground = args.dc_a * args.return_mohm
    available = args.allow_mv - args.reserve_mv - supply - ground
    result = dict(
        status="estimate" if available > 0 else "no_dynamic_margin",
        supply_drop_mv=supply,
        return_rise_mv=ground,
        dynamic_margin_mv=available,
        target_mohm=available / args.step_a if available > 0 else None,
        charge_margin_mv=None,
        effective_cap_uf=None,
        scope="Load-step droop only. No impedance curve, stability, thermal or EMC verdict.",
    )
    if args.hold_us is not None and available > 0:
        charge = available - args.edge_mv
        result["charge_margin_mv"] = charge
        if charge > 0:
            # A * us / mV = 1000 uF. The deficit is a rectangle, not a regulator model.
            result["effective_cap_uf"] = 1000 * args.step_a * args.hold_us / charge
        else:
            result["status"] = "no_charge_margin"
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for flag, help_text in (
        ("allow-mv", "one-sided allowable drop at the load, mV"),
        ("reserve-mv", "source tolerance and other independent allowances, mV"),
        ("dc-a", "final steady current after the positive step, A"),
        ("supply-mohm", "total supply path resistance, milliohms"),
        ("return-mohm", "total return path resistance, milliohms"),
        ("step-a", "positive load increment, A"),
    ):
        parser.add_argument("--" + flag, required=True, type=amount, help=help_text)
    parser.add_argument("--hold-us", type=amount, help="full current deficit duration, us")
    parser.add_argument("--edge-mv", type=amount, help="ESR/ESL allowance within transient, mV")
    args = parser.parse_args(argv)
    try:
        with localcontext() as ctx:
            ctx.prec = 96  # Resolve cancellation before classifying a small residual margin.
            result = calculate(args)
    except ValueError as exc:
        parser.error(str(exc))
    result["inputs"] = vars(args)
    print(json.dumps(result, default=float, allow_nan=False))
    return int(result["status"] != "estimate")


if __name__ == "__main__":
    sys.exit(main())
