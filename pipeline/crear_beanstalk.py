"""Crea roles de IAM y el entorno de Elastic Beanstalk (Docker, una instancia t3.micro, sin balanceador).
Sin --confirmar solo muestra el plan. Perfil `alerta`, us-east-1. Ninguna clave se escribe en archivos:
la clave de la BD se lee de SSM y se pasa como variable de entorno del entorno.
"""

import argparse
import json
import secrets
import sys
import time
from datetime import datetime

import boto3

CUENTA, BUCKET, VPC = "677265516068", "alerta-chaqueo-677265516068", "vpc-0ba15238ecf970e33"
SUBRED = "subnet-0597e34acb138e3c4"
APP, ENTORNO = "alerta-chaqueo", "alerta-chaqueo-api"
ROL_EC2, ROL_SERVICIO = "aws-elasticbeanstalk-ec2-role", "aws-elasticbeanstalk-service-role"
ETIQ = [{"Key": "proyecto", "Value": "alerta-chaqueo"}]
CONFIANZA = lambda svc: json.dumps({"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Principal": {"Service": svc}, "Action": "sts:AssumeRole"}]})
POLITICA_APP = {
    "Version": "2012-10-17",
    "Statement": [
        {"Effect": "Allow", "Action": ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream", "bedrock:ApplyGuardrail"], "Resource": "*"},
        {"Effect": "Allow", "Action": ["ssm:GetParameter"], "Resource": f"arn:aws:ssm:us-east-1:{CUENTA}:parameter/alerta-chaqueo/*"},
        {"Effect": "Allow", "Action": ["sns:Publish", "polly:SynthesizeSpeech"], "Resource": "*"},
        {"Effect": "Allow", "Action": ["s3:GetObject", "s3:ListBucket"], "Resource": [f"arn:aws:s3:::{BUCKET}", f"arn:aws:s3:::{BUCKET}/*"]},
    ],
}


def plan():
    print("PLAN (no se crea nada sin --confirmar)")
    print(f"  IAM      : rol '{ROL_EC2}' (WebTier + SSM + permisos de la app: Bedrock, SNS, Polly, leer /alerta-chaqueo/* y S3 del proyecto)")
    print(f"             rol '{ROL_SERVICIO}' (salud mejorada) y el perfil de instancia del primero")
    print(f"  Paquete  : data/despliegue/backend.zip -> s3://{BUCKET}/despliegue/")
    print(f"  Beanstalk: aplicacion '{APP}', entorno '{ENTORNO}', plataforma Docker (AL2023), SingleInstance, t3.micro,")
    print("             IP publica, SIN balanceador, grupo de seguridad alerta-chaqueo-web, health check /health")
    print("  Variables: DATABASE_URL (clave tomada de SSM), SECRET_KEY (nueva, guardada en SSM), ALLOWED_HOSTS=*, AWS_REGION")
    print("  Primer arranque: el contenedor carga esquema + datos de septiembre 2024 en RDS (si esta vacia)")


def roles(iam):
    for rol, svc, pols in [
        (ROL_EC2, "ec2.amazonaws.com", ["AWSElasticBeanstalkWebTier", "AmazonSSMManagedInstanceCore"]),
        (ROL_SERVICIO, "elasticbeanstalk.amazonaws.com", ["AWSElasticBeanstalkEnhancedHealth", "AWSElasticBeanstalkManagedUpdatesCustomerRolePolicy"]),
    ]:
        try:
            iam.create_role(RoleName=rol, AssumeRolePolicyDocument=CONFIANZA(svc), Tags=ETIQ)
        except iam.exceptions.EntityAlreadyExistsException:
            pass
        for p in pols:
            pref = "service-role/" if p == "AWSElasticBeanstalkEnhancedHealth" else ""
            iam.attach_role_policy(RoleName=rol, PolicyArn=f"arn:aws:iam::aws:policy/{pref}{p}")
    iam.put_role_policy(RoleName=ROL_EC2, PolicyName="alerta-chaqueo-app", PolicyDocument=json.dumps(POLITICA_APP))
    try:
        iam.create_instance_profile(InstanceProfileName=ROL_EC2, Tags=ETIQ)
        iam.add_role_to_instance_profile(InstanceProfileName=ROL_EC2, RoleName=ROL_EC2)
    except iam.exceptions.EntityAlreadyExistsException:
        pass
    time.sleep(15)


def crear(s):
    iam, ssm, rds, ec2, eb, s3 = (s.client(x) for x in ("iam", "ssm", "rds", "ec2", "elasticbeanstalk", "s3"))
    roles(iam)
    endpoint = rds.describe_db_instances(DBInstanceIdentifier="alerta-chaqueo-bd")["DBInstances"][0].get("Endpoint")
    if not endpoint:
        sys.exit("La BD aun no esta disponible.")
    clave = ssm.get_parameter(Name="/alerta-chaqueo/db-password", WithDecryption=True)["Parameter"]["Value"]
    try:
        sk = ssm.get_parameter(Name="/alerta-chaqueo/secret-key", WithDecryption=True)["Parameter"]["Value"]
    except ssm.exceptions.ParameterNotFound:
        sk = secrets.token_urlsafe(50)
        ssm.put_parameter(Name="/alerta-chaqueo/secret-key", Value=sk, Type="SecureString", Tags=ETIQ)
    web = ec2.describe_security_groups(Filters=[{"Name": "group-name", "Values": ["alerta-chaqueo-web"]}])["SecurityGroups"][0]["GroupId"]

    marca = datetime.now().strftime("%Y%m%d-%H%M%S")
    clave_s3 = f"despliegue/backend-{marca}.zip"
    s3.upload_file("data/despliegue/backend.zip", BUCKET, clave_s3)
    try:
        eb.create_application(ApplicationName=APP, Tags=ETIQ)
    except eb.exceptions.ClientError:
        pass
    eb.create_application_version(ApplicationName=APP, VersionLabel=marca, SourceBundle={"S3Bucket": BUCKET, "S3Key": clave_s3})
    stack = [x for x in eb.list_available_solution_stacks()["SolutionStacks"] if "Amazon Linux 2023" in x and "running Docker" in x][0]

    def o(ns, n, v):
        return {"Namespace": ns, "OptionName": n, "Value": v}

    env = {
        "DATABASE_URL": f"postgis://postgres:{clave}@{endpoint['Address']}:5432/alerta_chaqueo",
        "SECRET_KEY": sk, "ALLOWED_HOSTS": "*", "AWS_REGION": "us-east-1", "S3_BUCKET": BUCKET,
        "SESSION_COOKIE_SECURE": "false", "CSRF_COOKIE_SECURE": "false",
    }
    opciones = [
        o("aws:elasticbeanstalk:environment", "EnvironmentType", "SingleInstance"),
        o("aws:elasticbeanstalk:environment", "ServiceRole", ROL_SERVICIO),
        o("aws:autoscaling:launchconfiguration", "InstanceType", "t3.micro"),
        o("aws:autoscaling:launchconfiguration", "IamInstanceProfile", ROL_EC2),
        o("aws:autoscaling:launchconfiguration", "SecurityGroups", web),
        o("aws:ec2:instances", "InstanceTypes", "t3.micro"),
        o("aws:ec2:vpc", "VPCId", VPC), o("aws:ec2:vpc", "Subnets", SUBRED), o("aws:ec2:vpc", "AssociatePublicIpAddress", "true"),
        o("aws:elasticbeanstalk:environment:process:default", "HealthCheckPath", "/health"),
        o("aws:elasticbeanstalk:environment:process:default", "Port", "8000"),
    ] + [o("aws:elasticbeanstalk:application:environment", k, v) for k, v in env.items()]
    eb.create_environment(ApplicationName=APP, EnvironmentName=ENTORNO, VersionLabel=marca, SolutionStackName=stack, OptionSettings=opciones, Tags=ETIQ)
    print(f"Entorno {ENTORNO} creandose ({stack})...")
    while True:
        e = eb.describe_environments(EnvironmentNames=[ENTORNO])["Environments"][0]
        print(" ", e["Status"], e.get("Health"), flush=True)
        if e["Status"] in ("Ready", "Terminated"):
            print("URL: http://" + e.get("CNAME", "?"))
            return
        time.sleep(30)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--confirmar", action="store_true")
    a = ap.parse_args()
    if not a.confirmar:
        plan()
    else:
        if boto3.Session(profile_name="alerta").client("sts").get_caller_identity()["Account"] != CUENTA:
            sys.exit("Cuenta distinta. Aborto.")
        crear(boto3.Session(profile_name="alerta", region_name="us-east-1"))
