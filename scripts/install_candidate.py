"""Install only the pinned RC1 files from the owner's trusted research backup."""
import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

from backend.predictor import CONFIG_SHA256, RC_PATH, RC_SHA256, predict_agency


def install(archive):
    verified = {}
    with ZipFile(archive) as source:
        for path, digest in [(RC_PATH, RC_SHA256),
                             (RC_PATH.with_name("routing_config.json"), CONFIG_SHA256)]:
            with source.open("model_release/" + path.name) as entry:
                data = entry.read(1024 * 1024)
            if sha256(data).hexdigest() != digest:
                raise ValueError(f"Unexpected content for {path.name}")
            if path.exists() and path.read_bytes() != data:
                raise FileExistsError(f"Refusing to replace {path}")
            verified[path] = data

    RC_PATH.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    for path, data in verified.items():
        if not path.exists():
            with path.open("xb") as output:
                output.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    install(args.archive)
    for fields, expected in [
        (dict(complaint_type="HEAT/HOT WATER", descriptor="NO HEAT",
              borough="BROOKLYN", location_type="RESIDENTIAL BUILDING"), "HPD"),
        (dict(complaint_type="BROKEN PARKING METER", descriptor="GRAFFITI",
              borough="QUEENS", location_type="STREET"), "low_confidence"),
        (dict(complaint_type="ENCAMPMENT"), "sensitive_category"),
    ]:
        result = predict_agency(fields, candidate=True)
        if (result["recommended_agency"] or result["reason"]) != expected:
            raise RuntimeError(f"Failed candidate probe for {fields['complaint_type']}")
    print("RC1 verified locally. Three routing probes passed. Server settings unchanged.")


if __name__ == "__main__":
    main()
