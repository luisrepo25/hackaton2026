"""Publica el frontend (dist/alerta-chaqueo/browser) en AWS Amplify Hosting por subida manual (sin repo).
Reenvia /api/* al backend de Beanstalk (sin CORS ni contenido mixto). Perfil `alerta`, us-east-1.
"""

import io
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

import boto3

CUENTA = "677265516068"
BACKEND = "https://d1f1wijgwi4cct.cloudfront.net"
DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist" / "alerta-chaqueo" / "browser"
NOMBRE, RAMA = "alerta-chaqueo", "main"
REGLAS = [
    {"source": "/api/<*>", "target": f"{BACKEND}/api/<*>", "status": "200"},
    {"source": "</^[^.]+$|\\.(?!(css|gif|ico|jpg|js|png|txt|svg|woff|woff2|ttf|map|json|webp|webmanifest)$)([^.]+$)/>", "target": "/index.html", "status": "200"},
]

s = boto3.Session(profile_name="alerta", region_name="us-east-1")
if s.client("sts").get_caller_identity()["Account"] != CUENTA:
    sys.exit("Cuenta distinta. Aborto.")
am = s.client("amplify")
app = next((a for a in am.list_apps()["apps"] if a["name"] == NOMBRE), None)
if not app:
    app = am.create_app(name=NOMBRE, platform="WEB", customRules=REGLAS, tags={"proyecto": "alerta-chaqueo"})["app"]
else:
    am.update_app(appId=app["appId"], customRules=REGLAS)
app_id = app["appId"]
try:
    am.create_branch(appId=app_id, branchName=RAMA, stage="PRODUCTION")
except am.exceptions.BadRequestException:
    pass
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
    for p in DIST.rglob("*"):
        if p.is_file():
            z.write(p, p.relative_to(DIST).as_posix())
d = am.create_deployment(appId=app_id, branchName=RAMA)
req = urllib.request.Request(d["zipUploadUrl"], data=buf.getvalue(), method="PUT", headers={"Content-Type": "application/zip"})
urllib.request.urlopen(req).read()
job = am.start_deployment(appId=app_id, branchName=RAMA, jobId=d["jobId"])["jobSummary"]["jobId"]
while True:
    st = am.get_job(appId=app_id, branchName=RAMA, jobId=job)["job"]["summary"]["status"]
    print(st, flush=True)
    if st in ("SUCCEED", "FAILED", "CANCELLED"):
        break
    time.sleep(10)
print(f"URL: https://{RAMA}.{app['defaultDomain'] if 'defaultDomain' in app else am.get_app(appId=app_id)['app']['defaultDomain']}")
