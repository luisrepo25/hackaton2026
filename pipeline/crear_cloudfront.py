"""CloudFront delante de Beanstalk: HTTPS hacia el navegador, HTTP hacia la instancia. Sin cache (la API es dinamica
y el copiloto usa streaming). Perfil `alerta`, us-east-1. Clase de precio 100 (la mas barata)."""

import sys
import time

import boto3

CUENTA = "677265516068"
ORIGEN = "alerta-chaqueo-api.eba-wfptphre.us-east-1.elasticbeanstalk.com"
CACHING_DISABLED = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad"
TODOS_MENOS_HOST = "b689b0a8-53d0-40ab-baf2-68738e2966ac"  # AllViewerExceptHostHeader

s = boto3.Session(profile_name="alerta", region_name="us-east-1")
if s.client("sts").get_caller_identity()["Account"] != CUENTA:
    sys.exit("Cuenta distinta. Aborto.")
cf = s.client("cloudfront")
for d in cf.list_distributions().get("DistributionList", {}).get("Items", []):
    if d["Comment"] == "alerta-chaqueo-api":
        print("Ya existe:", d["Id"], d["DomainName"])
        sys.exit(0)
metodos = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
r = cf.create_distribution_with_tags(DistributionConfigWithTags={
    "DistributionConfig": {
        "CallerReference": f"alerta-{int(time.time())}",
        "Comment": "alerta-chaqueo-api",
        "Enabled": True,
        "PriceClass": "PriceClass_100",
        "Origins": {"Quantity": 1, "Items": [{
            "Id": "beanstalk", "DomainName": ORIGEN,
            "CustomOriginConfig": {"HTTPPort": 80, "HTTPSPort": 443, "OriginProtocolPolicy": "http-only",
                                   "OriginReadTimeout": 60, "OriginKeepaliveTimeout": 5},
        }]},
        "DefaultCacheBehavior": {
            "TargetOriginId": "beanstalk", "ViewerProtocolPolicy": "redirect-to-https", "Compress": True,
            "AllowedMethods": {"Quantity": 7, "Items": metodos, "CachedMethods": {"Quantity": 2, "Items": ["GET", "HEAD"]}},
            "CachePolicyId": CACHING_DISABLED, "OriginRequestPolicyId": TODOS_MENOS_HOST,
        },
    },
    "Tags": {"Items": [{"Key": "proyecto", "Value": "alerta-chaqueo"}]},
})
d = r["Distribution"]
print("Creada:", d["Id"], d["DomainName"], flush=True)
cf.get_waiter("distribution_deployed").wait(Id=d["Id"], WaiterConfig={"Delay": 20, "MaxAttempts": 60})
print("Desplegada: https://" + d["DomainName"])
