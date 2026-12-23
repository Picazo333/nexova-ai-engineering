"""Observa el Compose del checkout. Sólo genera capturas tras una prueba real de estado."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import subprocess
import sys
from urllib.parse import urlsplit

parser=argparse.ArgumentParser()
parser.add_argument("entorno",choices=["local","vps"])
parser.add_argument("--destino",type=Path,required=True)
args=parser.parse_args()
destino=args.destino.resolve()
if destino.is_relative_to(Path.cwd()):
    sys.exit("Guarda la evidencia fuera del checkout.")
proceso=subprocess.run([sys.executable,str(Path(__file__).with_name("verificar_34.py")),
                        "--observar-"+args.entorno],stdout=subprocess.PIPE,text=True,check=False)
r=json.loads(proceso.stdout)
if proceso.returncode or r["estado"]!="SONDAS_OK":
    sys.exit("WAIT · "+str(r.get("motivo","No se pudo verificar el stack.")))
from playwright.sync_api import sync_playwright
dc=["docker","compose"]
if args.entorno=="local":
    dc+=["--project-name","nexova-n34-revision"]
dc+=["-f","docker-compose.yml"]
if args.entorno=="vps":
    dc+=["-f","docker-compose.prod.yml"]
tabla=subprocess.run(dc+["ps","--format","table {{.Service}}\t{{.State}}\t{{.Health}}\t{{.Ports}}"],
                     check=True,stdout=subprocess.PIPE,text=True).stdout
if not all(x in tabla for x in ("uis","services")):
    sys.exit("WAIT · Los servicios no constan en la tabla.")
carpeta=destino/(args.entorno+"-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
carpeta.mkdir(parents=True,exist_ok=False)
(carpeta/"sondas.json").write_text(json.dumps(r,indent=2,ensure_ascii=False))
(carpeta/"compose-ps.txt").write_text(tabla)
with sync_playwright() as p:
    browser=p.firefox.launch(headless=True)
    pagina=browser.new_page(viewport={"width":1440,"height":920},service_workers="block")
    def limitado(route):
        u=urlsplit(route.request.url)
        if u.hostname in ("127.0.0.1","localhost") and u.port in (3000,3001,8000) and route.request.method=="GET":
            route.continue_()
        else:
            route.abort()
    pagina.route("**/*",limitado)
    pagina.set_content("""<!DOCTYPE html><meta charset="utf-8"><style>body{margin:40px;font:19px monospace}pre{padding:26px;background:#17292a;color:white;white-space:pre-wrap;overflow-wrap:anywhere;line-height:2}</style><h2>Docker Compose · Salida observada</h2><p></p><pre></pre>""")
    pagina.locator("p").evaluate("(n,t)=>n.textContent=t",args.entorno+" · "+r["instante"]+" · checkout "+r["checkout"])
    pagina.locator("pre").evaluate("(n,t)=>n.textContent=t",tabla)
    pagina.screenshot(path=carpeta/"compose-ps.png",full_page=True)
    for nombre,puerto,ruta in (("portal",3000,"/login"),("backoffice",3001,"/"),("api",8000,"/health")):
        respuesta=pagina.goto(f"http://127.0.0.1:{puerto}{ruta}",wait_until="load")
        if not respuesta or respuesta.status!=200:
            raise RuntimeError("No consta estado 200 en "+nombre)
        pagina.screenshot(path=carpeta/(nombre+".png"),animations="disabled")
    browser.close()
print(carpeta)
