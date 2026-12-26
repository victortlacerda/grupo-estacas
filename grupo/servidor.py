"""Servidor local da interface (http://127.0.0.1:porta). Só atende o próprio computador."""
from __future__ import annotations

import json
import math
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import calculo, caso as C, concreto, estrutura as E, fluxo

RAIZ = Path(__file__).resolve().parent.parent
INTERFACE = RAIZ / "interface"
TIPOS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".png": "image/png",
         ".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
         ".json": "application/json; charset=utf-8", ".txt": "text/plain; charset=utf-8"}
ESTADO = {"rodando": False, "log": [], "resultado": None, "erro": None}
TRAVA = threading.Lock()
PASTA = {"geo5": None}


def limpo(o):
    """JSON não tem infinito: vira null."""
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, dict):
        return {str(k): limpo(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [limpo(v) for v in o]
    return o.item() if hasattr(o, "item") else o


def catalogo():
    """Formas de bloco com os campos e a figura, e os valores com que um caso novo começa."""
    fs = []
    for f in E.FORMAS:
        e = {"forma": f["id"], **{k["id"]: k["padrao"] for k in f["campos"]}}
        cont, est = E.gerar(e) if f["campos"] and f["id"] != "geral" else ([], [])
        fs.append({**f, "contorno": cont, "estacas": est})
    return {"formas": fs, "padrao": json.loads((RAIZ / "exemplos" / "padrao.json").read_text(encoding="utf-8"))}


def croqui(caso):
    c = C.normalizar(caso)
    p = c["planta"]
    return {"contorno": p["contorno"], "estacas": p["estacas"], "d": c["estrutura"]["d"], "geo": c["geometria"], "NA": c["NA"],
            "camadas": [{k: cm[k] for k in ("nome", "z_topo", "z_base")} for cm in c["camadas"]]}


def resumo(caso):
    c = C.normalizar(caso)
    r = calculo.calcular(c)
    return {"ok": r["ok"], "avisos": c["avisos"] + r["avisos"], "blocos": r["blocos"], "N": r["N"]}


def _rodar(d):
    try:
        r = fluxo.executar(d["caso"], geo5=bool(d.get("geo5")), formatos=d.get("formatos") or ("pdf", "docx"), pasta_exe=PASTA["geo5"],
                           log=lambda s: ESTADO["log"].append(str(s)))
        base = Path(r["pasta"])
        ESTADO["resultado"] = {"ok": r["ok"], "pasta": r["pasta"], "comparacao": r["comparacao"],
                               "arquivos": {k: f"/resultados/{base.name}/{Path(v).name}" for k, v in r["arquivos"].items()}}
    except Exception as e:  # noqa: BLE001
        ESTADO["erro"] = str(e)
        if not isinstance(e, C.ErroCaso):
            ESTADO["log"].append(traceback.format_exc())
    finally:
        ESTADO["rodando"] = False


class Tratador(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _enviar(self, b, tipo, cod=200):
        self.send_response(cod)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _json(self, obj, cod=200):
        self._enviar(json.dumps(limpo(obj), ensure_ascii=False, default=str).encode("utf-8"), TIPOS[".json"], cod)

    def _local(self):
        """Só pedidos feitos ao próprio endereço local (impede outra página de usar o servidor)."""
        h = (self.headers.get("Host") or "").split(":")[0]
        o = self.headers.get("Origin")
        return h in ("127.0.0.1", "localhost") and (not o or urlparse(o).hostname in ("127.0.0.1", "localhost"))

    def do_GET(self):
        if not self._local():
            return self.send_error(403)
        u = unquote(urlparse(self.path).path)
        if u == "/api/catalogo":
            return self._json(catalogo())
        if u == "/api/exemplos":
            return self._json([{"nome": p.stem, "caso": json.loads(p.read_text(encoding="utf-8"))} for p in sorted((RAIZ / "exemplos").glob("*.json")) if p.stem != "padrao"])
        if u == "/api/estado":
            return self._json(ESTADO)
        raiz, rel = (fluxo.RESULTADOS, u[len("/resultados/"):]) if u.startswith("/resultados/") else (INTERFACE, u.strip("/") or "index.html")
        arq = (raiz / rel).resolve()
        if arq.is_relative_to(raiz.resolve()) and arq.is_file() and arq.suffix in TIPOS:
            return self._enviar(arq.read_bytes(), TIPOS[arq.suffix])
        self.send_error(404)

    def do_POST(self):
        if not self._local():
            return self.send_error(403)
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            u = urlparse(self.path).path
            if u == "/api/croqui":
                return self._json(croqui(d["caso"]))
            if u == "/api/calcular":
                return self._json(resumo(d["caso"]))
            if u.startswith("/api/otimizador/"):               # módulo opcional: sem ele, o resto do programa segue igual
                from . import otimizador
                return self._json(otimizador.atender(u.rsplit("/", 1)[1], d))
            if u == "/api/modulos":
                fck = float(d["fck"] or 0)
                if not 20 <= fck <= 90:
                    raise C.ErroCaso("fck: informe um valor entre 20 e 90 MPa")
                E_ = concreto.ecs(fck, 1.0)
                return self._json({"Ecm": round(E_), "G": round(E_ / 2.4)})
            if u == "/api/executar":
                C.normalizar(d["caso"])
                with TRAVA:
                    if ESTADO["rodando"]:
                        return self._json({"erro": "Já há um cálculo rodando"}, 409)
                    ESTADO.update(rodando=True, log=[], resultado=None, erro=None)
                threading.Thread(target=_rodar, args=(d,), daemon=True).start()
                return self._json({"ok": True})
        except (C.ErroCaso, KeyError, ValueError, TypeError, ArithmeticError) as e:
            return self._json({"erro": str(e)}, 400)
        self.send_error(404)


class Servidor(ThreadingHTTPServer):
    allow_reuse_address = False            # no Windows, True deixaria dois programas na mesma porta


def servir(porta=8830, abrir=True, pasta_exe=None):
    PASTA["geo5"] = pasta_exe
    for p in range(porta, porta + 20):         # outro programa pode estar usando a porta: tenta a seguinte
        try:
            srv = Servidor(("127.0.0.1", p), Tratador)
            break
        except OSError:
            continue
    else:
        raise SystemExit(f"As portas {porta} a {porta + 19} estão em uso. Rode com --porta outro número.")
    url = f"http://127.0.0.1:{p}/"
    print(f"Grupo de estacas: {url} (feche esta janela para encerrar)", flush=True)
    if abrir:
        webbrowser.open(url)
    srv.serve_forever()
