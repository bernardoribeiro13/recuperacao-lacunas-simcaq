#!/usr/bin/env python3
"""Repescagem dos arquivos vazios ("result": []) dos indicadores macros e micros.

Refaz a chamada de cada arquivo de plano/plano_vazios_indicadores.json, com a URL do script que fez a coleta:
  RECUPERADO       HTTP 200 com dados -> salva em <saida>/recuperados, na mesma organizacao e formato do dataset
  CONTINUA_VAZIO   HTTP 200 com []    -> nao grava; a API confirma que nao ha dado
  ERRO_*           4xx / 5xx / rede / resposta invalida -> nao grava; o codigo vai para o log
  NAO_EXECUTADO    o endpoint falhou varias vezes seguidas e o resto dele foi pulado (os outros endpoints continuam)

  python refazer_indicadores.py <saida>
  python refazer_indicadores.py <saida> --conferir     # falha se algum arquivo ficou com erro ou sem executar

Usa o motor de requisicao de refazer_lacunas.py. Somente biblioteca padrao.
"""
import argparse
import csv
import json
import os
import sys
import threading
import urllib.parse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

import refazer_lacunas as rl

AQUI = os.path.dirname(os.path.abspath(__file__))
COLS = ["indicador", "endpoint", "cruzamento", "ano", "arquivo", "status", "http", "tentativas", "linhas", "erro", "url",
        "ts"]
FEITOS = ("RECUPERADO", "CONTINUA_VAZIO")


def escrever_csv(caminho, regs):
    with open(caminho, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(COLS)
        w.writerows([["" if r[c] is None else r[c] for c in COLS] for r in regs])


def executar(args):
    with open(args.plano, encoding="utf-8") as f:
        itens = json.load(f)["itens"]
    if args.limite:
        itens = itens[:args.limite]
    os.makedirs(args.saida, exist_ok=True)
    limitador, parar, trava = rl.Limitador(args.max_por_seg), threading.Event(), threading.Lock()
    seguidas, bloqueados, regs = Counter(), set(), []
    flog = open(os.path.join(args.saida, "log_indicadores.jsonl"), "w", encoding="utf-8")

    def refazer(it):
        indicador, cruz, nome = it["arquivo"].split("/")
        endpoint = urllib.parse.urlsplit(it["url"]).path.rsplit("/", 1)[1]
        reg = {"indicador": indicador, "endpoint": endpoint, "cruzamento": cruz, "ano": nome[-9:-5],
               "arquivo": it["arquivo"], "url": it["url"], "http": None, "tentativas": 0, "linhas": None, "erro": None}
        if endpoint in bloqueados:
            reg["status"], reg["erro"] = "NAO_EXECUTADO", "endpoint com falhas seguidas"
        else:
            # o plano guarda a URL ja codificada; o motor codifica de novo, entao ela vai decodificada
            st, reg["http"], reg["tentativas"], result, reg["erro"] = rl.buscar(
                urllib.parse.unquote(it["url"]), args, limitador, parar)
            reg["status"] = {"CAPTURADO": "RECUPERADO", "CAPTURADO_VAZIO": "CONTINUA_VAZIO"}.get(st, st)
            if result is not None:
                reg["linhas"] = len(result)
            if reg["status"] == "RECUPERADO":
                destino = os.path.join(args.saida, "recuperados", *it["arquivo"].split("/"))
                os.makedirs(os.path.dirname(destino), exist_ok=True)
                with open(destino, "w", encoding="utf-8", newline="\r\n") as f:
                    json.dump({"result": result}, f, ensure_ascii=False, indent=4)
        reg["ts"] = rl.agora()
        with trava:
            if reg["status"] in rl.TRANSITORIAS:
                seguidas[endpoint] += 1
                if seguidas[endpoint] >= args.max_falhas_seguidas and endpoint not in bloqueados:
                    bloqueados.add(endpoint)
                    print(f"!! {endpoint}: {seguidas[endpoint]} falhas seguidas; o resto dele sera pulado", flush=True)
            elif reg["status"] != "NAO_EXECUTADO":
                seguidas[endpoint] = 0
            regs.append(reg)
            flog.write(json.dumps(reg, ensure_ascii=False) + "\n")
            flog.flush()
            if len(regs) % 50 == 0 or len(regs) == len(itens):
                print(f"  {len(regs)}/{len(itens)}  {dict(Counter(r['status'] for r in regs))}", flush=True)

    with ThreadPoolExecutor(args.workers) as ex:
        list(ex.map(refazer, itens))
    flog.close()

    regs.sort(key=lambda r: r["arquivo"])
    escrever_csv(os.path.join(args.saida, "resultado.csv"), regs)
    escrever_csv(os.path.join(args.saida, "continua_vazio_na_api.csv"),
                 [r for r in regs if r["status"] == "CONTINUA_VAZIO"])
    escrever_csv(os.path.join(args.saida, "recuperados_com_dados.csv"), [r for r in regs if r["status"] == "RECUPERADO"])
    escrever_csv(os.path.join(args.saida, "pendentes.csv"), [r for r in regs if r["status"] not in FEITOS])
    cont, por = Counter(r["status"] for r in regs), defaultdict(Counter)
    for r in regs:
        por[(r["indicador"], r["endpoint"])][r["status"]] += 1
    erros = lambda c: sum(c[s] for s in rl.FALHAS)
    md = ["## Repescagem dos indicadores macros e micros", "", f"- Arquivos vazios no plano: **{len(itens)}**",
          f"- Tinham `[]` e agora vieram com dado: **{cont['RECUPERADO']}**",
          f"- Continuam `[]` na API (HTTP 200): **{cont['CONTINUA_VAZIO']}**",
          f"- Erro (4xx/5xx/rede): **{erros(cont)}**",
          f"- Nao executados: **{cont['NAO_EXECUTADO']}**", "",
          "| Indicador | Endpoint | Recuperados | Continua vazio | Erros | Nao executados |", "|---|---|---:|---:|---:|---:|"]
    md += [f"| {i} | {e} | {c['RECUPERADO']} | {c['CONTINUA_VAZIO']} | {erros(c)} | {c['NAO_EXECUTADO']} |"
           for (i, e), c in sorted(por.items())]
    texto = "\n".join(md) + "\n"
    with open(os.path.join(args.saida, "resumo.md"), "w", encoding="utf-8") as f:
        f.write(texto)
    print("\n" + texto)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(texto)


def conferir(args):
    with open(os.path.join(args.saida, "log_indicadores.jsonl"), encoding="utf-8") as f:
        regs = [json.loads(linha) for linha in f]
    faltam = [r for r in regs if r["status"] not in FEITOS]
    if faltam or not regs:
        sys.exit(f"{len(faltam)} arquivos ficaram com erro ou sem executar: veja pendentes.csv")
    print(f"todos os {len(regs)} arquivos tiveram resposta da API")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("saida")
    ap.add_argument("--plano", default=os.path.join(AQUI, "plano", "plano_vazios_indicadores.json"))
    ap.add_argument("--conferir", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--max-por-seg", type=float, default=2.0)
    ap.add_argument("--tentativas", type=int, default=4)
    ap.add_argument("--espera", type=float, default=2.0)
    ap.add_argument("--timeout", type=float, default=60.0)
    ap.add_argument("--max-falhas-seguidas", type=int, default=25, help="por endpoint")
    ap.add_argument("--limite", type=int, default=0, help="teste: so as N primeiras (0 = tudo)")
    ap.add_argument("--api-base", help="troca esquema+host (testes)")
    args = ap.parse_args()
    (conferir if args.conferir else executar)(args)


if __name__ == "__main__":
    main()
