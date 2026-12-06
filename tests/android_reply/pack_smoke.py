"""Install a synthetic entry point in a locally built Wear fixture, retaining its complete Java runtime."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

parser = argparse.ArgumentParser()
parser.add_argument("unsigned_fixture", type=Path)
parser.add_argument("build_tools", type=Path)
parser.add_argument("directory", type=Path)
args = parser.parse_args()
args.directory.mkdir(parents=True, exist_ok=True)
entry = "tg_ascii_watch/__main__"
host = "assets/chaquopy/app.imy"
stream = BytesIO()
intermediate = args.directory / "probe.apk"
with ZipFile(args.unsigned_fixture) as apk:
    assert not any(name.startswith("META-INF/") and name.endswith(".RSA") for name in apk.namelist())
    with ZipFile(BytesIO(apk.read(host))) as original, ZipFile(stream, "w") as replacement:
        for record in original.infolist():
            if record.filename not in (entry + ".py", entry + ".pyc"):
                replacement.writestr(record, original.read(record))
        replacement.write(Path(__file__).with_name("smoke_runtime.py"), entry + ".py")
    app = stream.getvalue()
    with ZipFile(intermediate, "w") as new:
        for record in apk.infolist():
            payload = app if record.filename == host else apk.read(record)
            if record.filename == "assets/chaquopy/build.json":
                spec = json.loads(payload)
                spec["assets"]["app.imy"] = hashlib.sha1(app).hexdigest()
                payload = json.dumps(spec).encode()
            new.writestr(record, payload)

aligned = args.directory / "aligned.apk"
subprocess.run([args.build_tools / "zipalign", "-P", "16", "-f", "4", intermediate, aligned], check=True)
key = args.directory / "fixture.p12"
if not key.exists():
    subprocess.run(["keytool", "-genkeypair", "-keystore", key, "-alias", "fixture", "-dname",
                    "CN=Disposable synthetic QA", "-storepass", "synthetic-only", "-keypass", "synthetic-only",
                    "-keyalg", "RSA", "-validity", "2"], check=True)
subprocess.run([args.build_tools / "apksigner", "sign", "--ks", key, "--ks-pass", "pass:synthetic-only",
                "--out", args.directory / "fixture-signed.apk", aligned], check=True)
