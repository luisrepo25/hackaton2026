"""Crea la red minima y la base RDS PostgreSQL (PostGIS) de Alerta Chaqueo. Sin --confirmar solo muestra el plan.

Perfil AWS `alerta`, us-east-1. La clave de la BD NO se escribe en archivos: se genera y se guarda en
SSM Parameter Store (SecureString) en /alerta-chaqueo/db-password.
"""

import argparse
import secrets
import sys
import time

import boto3

CUENTA = "677265516068"
VPC = "vpc-0ba15238ecf970e33"  # VPC por defecto
SG_WEB = "alerta-chaqueo-web"
SG_BD = "alerta-chaqueo-bd"
GRUPO_SUBREDES = "alerta-chaqueo-subredes"
INSTANCIA = "alerta-chaqueo-bd"
PARAM_CLAVE = "/alerta-chaqueo/db-password"
ETIQUETAS = [{"Key": "proyecto", "Value": "alerta-chaqueo"}]


def sesion():
    s = boto3.Session(profile_name="alerta", region_name="us-east-1")
    if s.client("sts").get_caller_identity()["Account"] != CUENTA:
        sys.exit("Cuenta distinta a la esperada. Aborto.")
    return s


def plan():
    print("PLAN (no se crea nada sin --confirmar)")
    print(f"  Seguridad : grupo '{SG_WEB}' (servidor web: entra 80 desde internet) y '{SG_BD}' (solo 5432 desde '{SG_WEB}')")
    print(f"  Subredes  : grupo '{GRUPO_SUBREDES}' con las subredes de la VPC por defecto")
    print(f"  RDS       : '{INSTANCIA}' PostgreSQL 16 db.t4g.micro, 20 GB gp3, una sola zona, SIN acceso publico,")
    print("              backups 1 dia, sin proteccion de borrado (para poder eliminarla), BD 'alerta_chaqueo'")
    print(f"  Clave     : se genera al azar y se guarda en SSM SecureString {PARAM_CLAVE} (no en archivos)")
    print("  Costo     : db.t4g.micro + 20 GB sale de los creditos; borrar la BD al terminar la hackathon")


def crear(s):
    ec2, rds, ssm = s.client("ec2"), s.client("rds"), s.client("ssm")

    def grupo(nombre, desc):
        r = ec2.describe_security_groups(Filters=[{"Name": "group-name", "Values": [nombre]}, {"Name": "vpc-id", "Values": [VPC]}])
        if r["SecurityGroups"]:
            return r["SecurityGroups"][0]["GroupId"]
        return ec2.create_security_group(
            GroupName=nombre, Description=desc, VpcId=VPC,
            TagSpecifications=[{"ResourceType": "security-group", "Tags": ETIQUETAS}],
        )["GroupId"]

    def permitir(gid, permiso):
        try:
            ec2.authorize_security_group_ingress(GroupId=gid, IpPermissions=[permiso])
        except ec2.exceptions.ClientError as e:
            if "Duplicate" not in str(e):
                raise

    web = grupo(SG_WEB, "Servidor web Alerta Chaqueo")
    permitir(web, {"IpProtocol": "tcp", "FromPort": 80, "ToPort": 80, "IpRanges": [{"CidrIp": "0.0.0.0/0", "Description": "http"}]})
    bd = grupo(SG_BD, "BD Alerta Chaqueo: solo desde el servidor web")
    permitir(bd, {"IpProtocol": "tcp", "FromPort": 5432, "ToPort": 5432, "UserIdGroupPairs": [{"GroupId": web, "Description": "web"}]})
    print(f"Grupos de seguridad: web={web} bd={bd}")

    subredes = [n["SubnetId"] for n in ec2.describe_subnets(Filters=[{"Name": "vpc-id", "Values": [VPC]}])["Subnets"]]
    try:
        rds.create_db_subnet_group(DBSubnetGroupName=GRUPO_SUBREDES, DBSubnetGroupDescription="Alerta Chaqueo", SubnetIds=subredes, Tags=ETIQUETAS)
    except rds.exceptions.DBSubnetGroupAlreadyExistsFault:
        pass

    clave = secrets.token_urlsafe(24).replace("-", "x").replace("_", "y")
    ssm.put_parameter(Name=PARAM_CLAVE, Value=clave, Type="SecureString", Overwrite=False, Tags=ETIQUETAS)
    rds.create_db_instance(
        DBInstanceIdentifier=INSTANCIA, Engine="postgres", EngineVersion="16.16", DBInstanceClass="db.t4g.micro",
        AllocatedStorage=20, StorageType="gp3", MasterUsername="postgres", MasterUserPassword=clave,
        DBName="alerta_chaqueo", DBSubnetGroupName=GRUPO_SUBREDES, VpcSecurityGroupIds=[bd],
        PubliclyAccessible=False, MultiAZ=False, BackupRetentionPeriod=1, DeletionProtection=False,
        StorageEncrypted=True, AutoMinorVersionUpgrade=True, Tags=ETIQUETAS,
    )
    print("Creando la base (tarda ~5-10 min)...")
    while True:
        d = rds.describe_db_instances(DBInstanceIdentifier=INSTANCIA)["DBInstances"][0]
        if d["DBInstanceStatus"] == "available":
            print("Lista:", d["Endpoint"]["Address"])
            return
        time.sleep(30)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--confirmar", action="store_true")
    a = ap.parse_args()
    if not a.confirmar:
        plan()
    else:
        crear(sesion())
