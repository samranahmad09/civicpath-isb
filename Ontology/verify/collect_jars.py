import shutil
import sys
import zipfile
from pathlib import Path

protege = Path(sys.argv[1])
target = Path(__file__).resolve().parent / "jars"
target.mkdir(exist_ok=True)
for jar in list((protege / "bundles").glob("*.jar")) + list((protege / "plugins").glob("org.semanticweb.hermit-*.jar")):
    shutil.copy(jar, target / jar.name)
    with zipfile.ZipFile(jar) as archive:
        for name in archive.namelist():
            if name.endswith(".jar"):
                (target / Path(name).name).write_bytes(archive.read(name))
print(f"{len(list(target.glob('*.jar')))} jars in {target}")
