#!/usr/bin/env python3
"""N34. Desde la raíz del checkout. Sin argumentos sólo comprueba requisitos.
--local crea un stack en una máquina de desarrollo dedicada.
--observar-local vuelve a comprobar el proyecto local de revisión ya iniciado.
--observar-vps consulta un despliegue existente desde su propio host.
No inicia sesiones remotas, no despliega producción y no elimina recursos.
"""
from pathlib import Path
import argparse, datetime as dt, http.client, json, os, re, subprocess, sys

class Pendiente(Exception):
    pass

def run(args,timeout=60):
    try:
        p=subprocess.run(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                         text=True,timeout=timeout,check=False)
    except FileNotFoundError:
        raise Pendiente("Falta "+args[0]) from None
    except (OSError,subprocess.TimeoutExpired):
        raise Pendiente("No se pudo completar "+args[0]) from None
    if p.returncode:
        raise Pendiente("Comando fallido en "+args[0]+" (código "+str(p.returncode)+")")
    return p.stdout.strip()

def http_local(port,path):
    conn=http.client.HTTPConnection("127.0.0.1",port,timeout=12)
    try:
        conn.request("GET",path)
        return conn.getresponse().status
    except (OSError,http.client.HTTPException):
        raise Pendiente("Sin respuesta local en "+str(port)) from None
    finally:
        conn.close()

def require(ok,step):
    if not ok: raise Pendiente(step)

def check(mode,info,cmd=run,probe=http_local):
    info.update(ambito=mode,instante=dt.datetime.now(dt.timezone.utc).isoformat(),pasos=[])
    steps=info['pasos']
    def stage(label,argv,timeout=60):
        info['fase']=label
        text=cmd(argv,timeout)
        steps.append(label)
        return text
    sha=stage("revisión",['git','rev-parse','HEAD'])
    require(re.fullmatch('[0-9a-f]{40}',sha),"revisión incompleta")
    info['checkout']=sha
    changed=stage("árbol",['git','status','--porcelain','--untracked-files=normal'])
    info["checkout_limpio"]=not bool(changed)
    require(not changed,"El checkout debe estar limpio para asociar el recibo al SHA")
    dc=['docker','compose']
    version=stage("versión",dc+["version","--short"])
    ver=re.match(r'^v?(\d+)\.(\d+)',version)
    require(ver and tuple(map(int,ver.groups()))>=(2,24),"Se necesita Compose >= 2.24")
    info["compose"]=version
    context=stage("contexto local",["docker","context","inspect","--format","{{.Endpoints.docker.Host}}"])
    require(context.startswith(("unix://","npipe://")),"Se requiere motor local")
    require(not os.getenv('DOCKER_HOST'),"Retirar la selección externa del motor")
    stage("motor",["docker","info","--format","{{.ServerVersion}}"])
    prod=mode=="observación VPS"
    if not prod: dc+=["--project-name","nexova-n34-revision"]
    dc+=["-f","docker-compose.yml"]
    if prod:dc+=["-f","docker-compose.prod.yml"]
    stage("contrato",dc+["config","--quiet"])
    expected={"services","uis","qdrant"}
    require(expected<=set(stage("servicios",dc+["config","--services"]).splitlines()),"Faltan servicios")
    if mode=="previo":return
    if mode=="local":
        require(not stage("ocupación",dc+["ps","-aq"]),"El proyecto de revisión ya existe")
        nets=stage("red",["docker","network","ls","--format","{{.Name}}"]).splitlines()
        require('monorepo-dev' not in nets,"La red monorepo-dev ya está en uso")
        stage("build",dc+["build","uis","services"],1800)
        stage("arranque",dc+["up","--detach","--no-build","--wait","--wait-timeout","780"],900)
    raw=stage("estado",dc+["ps","--format","json"])
    rows=json.loads(raw) if raw.startswith('[') else [json.loads(s) for s in raw.splitlines() if s.strip()]
    brief=[]
    for s in sorted(expected):
        matches=[r for r in rows if r.get("Service")==s]
        require(len(matches)==1 and matches[0].get("State")=="running","Revisar estado de "+s)
        row=matches[0]
        if s!="qdrant": require(row.get("Health")=="healthy","Falta salud de "+s)
        brief.append({"servicio":s,"estado":row["State"],"salud":row.get("Health"),"id":row.get("ID","")[:12]})
    info["contenedores"]=brief
    info["puertos_tcp"]={}
    for service,ports in (("uis",(3000,3001)),("services",(8000,))):
        info["fase"]="puertos de "+service
        published=next(row for row in rows if row.get("Service")==service).get("Publishers") or []
        for port in ports:
            require(any(isinstance(p,dict) and p.get("Protocol")=="tcp"
                        and p.get("PublishedPort")==p.get("TargetPort")==port
                        for p in published),
                    f"Falta el puerto TCP {port}:{port} en {service}")
        info["puertos_tcp"][service]=list(ports)
    info["http"]={}
    for port,path in ((3000,"/login"),(3001,"/"),(8000,"/health")):
        info['fase']=str(port)+path
        status=probe(port,path)
        info['http'][info['fase']]=status
        require(status==200,"Se esperaba HTTP 200 en "+str(port)+path+" sin seguir redirecciones")
    if mode=="local":
        js="fetch('http://services:8000/health',{redirect:'error',signal:AbortSignal.timeout(5000)}).then(r=>process.exit(r.status===200?0:1)).catch(()=>process.exit(1))"
        stage("uis → services:8000",dc+["exec","-T","uis","node","-e",js])
    info["alcance"]="Salud local observable. Probar recarga en navegador y documentar VPS aparte. El SHA del checkout no identifica la imagen en ejecución."
    info["fase"]="fin"

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    exclusive=parser.add_mutually_exclusive_group()
    exclusive.add_argument("--local",action="store_true")
    exclusive.add_argument("--observar-local",action="store_true")
    exclusive.add_argument("--observar-vps",action="store_true")
    args=parser.parse_args()
    mode=("local" if args.local else "observación local" if args.observar_local
          else "observación VPS" if args.observar_vps else "previo")
    info={"estado":"WAIT"}
    try:
        require(Path("docker-compose.yml").is_file(),"Ejecutar en la raíz del repo")
        check(mode,info)
        info["estado"]="PREVIO_OK" if mode=="previo" else "SONDAS_OK"
    except Pendiente as exc:info["motivo"]=str(exc)
    except (ValueError,TypeError,KeyError):info["motivo"]="Formato de respuesta inesperado"
    print(json.dumps(info,ensure_ascii=False,indent=2))
    return 2 if info['estado']=="WAIT" else 0

if __name__=="__main__":sys.exit(main())
