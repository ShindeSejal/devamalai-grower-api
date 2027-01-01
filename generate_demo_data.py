"""Generate a tiny, entirely invented local fixture; never copy real records."""
import csv
from pathlib import Path


def write_csv(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(fields)
        writer.writerows(rows)


def generate(directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    paths = [directory / name for name in ("growers.csv", "bills.csv", "access.csv")]
    if any(path.exists() for path in paths):
        raise FileExistsError("Fixture files already exist; refusing to overwrite them.")
    growers = [("DEMO-A", "Example Grower A", "DEMO-CENTRE-1"),
               ("DEMO-B", "Example Grower B", "DEMO-CENTRE-1"),
               ("DEMO-C", "Example Grower C", "DEMO-CENTRE-2")]
    write_csv(paths[0], ("grower_code", "name", "centre_id"), growers)
    rows = [
        (code, f"2026-0{month}-C1", 1, "10.00", "100.00", "10.00", "90.00",
         f"2026-0{month}-10")
        for code, _, _ in growers for month in (5, 6, 7, 8)
    ]
    rows.append(("DEMO-A", "2026-08-C1", 2, "11.00", "110.00", "10.00",
                 "100.00", "2026-08-10"))
    write_csv(paths[1], ("grower_code", "cycle", "version", "kg", "gross_inr",
                         "deductions_inr", "net_inr", "paid_on"), rows)
    # Deliberately non-dialable identifiers, not personal phone numbers.
    access = [
        ("0000000001", "Example Grower A", "grower", "DEMO-A", ""),
        ("0000000002", "Example Grower B", "grower", "DEMO-B", ""),
        ("0000000003", "Example Grower C", "grower", "DEMO-C", ""),
        ("0000000004", "Example Expired Helper", "helper", "DEMO-A", "2026-12-14"),
        ("0000000005", "Example Boundary Helper", "helper", "DEMO-A", "2026-12-15"),
        ("0000000006", "Example Clerk", "clerk", "DEMO-CENTRE-1", ""),
        ("0000000001", "Example Grower A", "helper", "DEMO-B", "2026-12-15"),
    ]
    write_csv(paths[2], ("phone", "name", "role", "for_grower_or_centre", "valid_until"), access)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path(__file__).parent / "data")
    args = parser.parse_args()
    generate(args.directory)
    print("Created independently invented demo CSVs.")
