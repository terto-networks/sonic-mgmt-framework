#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Guarda do reinicio no klish TertoOS (tertoos#527).

Por que existe: no ZX530S/CTC7132 um reboot cru do Linux (`reboot`,
`systemctl reboot`, `shutdown -r` ...) ja' CONGELOU a caixa ("Reboot failed --
System halted"): so' um power-cycle no local recupera, e em campo isso e' um
tecnico indo ao POP. O unico reinicio seguro e' o `reload confirm`
(tertoos-cli reload force -> watchdog SP805).

O que o teste garante (so python3 da stdlib):
  1. exec-view e privileged-view tem o comando `reboot`, e o ACTION dele e' SO
     um `echo "..."` (sem ; && || | $( ` > <) que cita `reload confirm`.
  2. Nenhum ACTION da arvore chama um reinicio cru do Linux. O texto entre
     aspas e' ignorado (mensagens podem falar "reboot"); comentarios XML nao
     sao ACTION. O caminho certo (`tertoos-cli reload force`) nao casa.

Uso:
  python3 CLI/clitree/scripts/test_reboot_guard.py            # arvore do repo
  python3 CLI/clitree/scripts/test_reboot_guard.py --xml X.xml [--xml Y.xml]
  python3 CLI/clitree/scripts/test_reboot_guard.py --self-test
  make -C CLI/clitree test-reboot-guard
Sai com 0 se tudo passa, 1 se algo falha.
"""
import argparse
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

NS = "{http://www.dellemc.com/sonic/XMLSchema}"
GUARDED_VIEWS = ("exec-view", "privileged-view")

# Reinicio cru do Linux. `\b` dos dois lados: "reboot_hw", "rebooted" e
# "tertoos-cli reload force" nao casam.
RAW_RESTART = re.compile(
    r"(?<![\w-])("
    r"reboot|poweroff|halt|"
    r"systemctl\s+(?:--\S+\s+)*(?:reboot|kexec|poweroff|halt)|"
    r"shutdown\s+(?:-\w+\s+)*-r|"
    r"(?:tel)?init\s+[06]"
    r")(?![\w-])"
)
QUOTED = re.compile(r'"(?:[^"\\]|\\.)*"|\'[^\']*\'')
SHELL_META = re.compile(r"[;&|`<>]|\$\(")
ECHO_ONLY = re.compile(r'^\s*echo\s+"[^"]*"\s*$')


def strip_quotes(text):
    return QUOTED.sub('""', text)


def actions(cmd):
    out = []
    for act in cmd.findall(NS + "ACTION"):
        out.append((act.text or "").strip())
    return out


def iter_commands(root):
    for view in root.iter(NS + "VIEW"):
        vname = view.get("name", "")
        for cmd in view.findall(NS + "COMMAND"):
            yield vname, cmd


def check_trees(trees):
    """trees: lista de (arquivo, raiz). Devolve a lista de erros."""
    errors = []
    found = {v: [] for v in GUARDED_VIEWS}

    for path, root in trees:
        name = os.path.basename(path)
        for vname, cmd in iter_commands(root):
            cname = cmd.get("name", "")
            acts = actions(cmd)

            if cname == "reboot" and vname in found:
                found[vname].append(name)
                if len(acts) != 1:
                    errors.append(f"{name}: {vname} 'reboot' must have exactly one ACTION")
                    continue
                act = acts[0]
                if not ECHO_ONLY.match(act) or SHELL_META.search(strip_quotes(act)):
                    errors.append(f"{name}: {vname} 'reboot' ACTION must be a single echo: {act!r}")
                if "reload confirm" not in act:
                    errors.append(f"{name}: {vname} 'reboot' message must point to 'reload confirm'")

            for act in acts:
                m = RAW_RESTART.search(strip_quotes(act))
                if m:
                    errors.append(
                        f"{name}: {vname} '{cname}' ACTION runs a raw restart "
                        f"({m.group(1)!r}); use 'tertoos-cli reload force': {act!r}"
                    )

    for vname, files in found.items():
        if not files:
            errors.append(f"{vname}: missing the 'reboot' guard command")
        elif len(files) > 1:
            errors.append(f"{vname}: 'reboot' defined more than once ({', '.join(files)})")
    return errors


def load(paths):
    trees = []
    for p in paths:
        trees.append((p, ET.parse(p).getroot()))
    return trees


def default_paths():
    here = os.path.dirname(os.path.abspath(__file__))
    return sorted(glob.glob(os.path.join(here, "..", "cli-xml", "tertoos", "*.xml")))


# ---- auto-teste: o guarda tem de pegar os casos ruins --------------------------

def _tree(body):
    xml = (
        '<CLISH_MODULE xmlns="http://www.dellemc.com/sonic/XMLSchema">'
        + body
        + "</CLISH_MODULE>"
    )
    return ("synthetic.xml", ET.fromstring(xml))


def _views(exec_action, priv_action, extra=""):
    return _tree(
        '<VIEW name="exec-view"><COMMAND name="reboot"><ACTION>'
        + exec_action
        + '</ACTION></COMMAND></VIEW>'
        '<VIEW name="privileged-view"><COMMAND name="reboot"><ACTION>'
        + priv_action
        + "</ACTION></COMMAND>"
        + extra
        + "</VIEW>"
    )


GOOD = 'echo "% \'reboot\' is not supported. Run: reload confirm"'


def self_test():
    cases = [
        ("bom", _views(GOOD, GOOD), 0),
        ("reload confirm valido", _views(GOOD, GOOD,
            '<COMMAND name="reload confirm"><ACTION>tertoos-cli reload force</ACTION></COMMAND>'), 0),
        ("mensagem fala reboot entre aspas", _views(GOOD, GOOD,
            '<COMMAND name="x"><ACTION>echo "Reboot to apply"</ACTION></COMMAND>'), 0),
        ("sem guarda na exec-view", _tree(
            '<VIEW name="exec-view"/><VIEW name="privileged-view"><COMMAND name="reboot">'
            "<ACTION>" + GOOD + "</ACTION></COMMAND></VIEW>"), 1),
        ("guarda que reinicia", _views(GOOD, GOOD + " ; reboot"), 2),
        ("guarda sem reload confirm", _views(GOOD, 'echo "no"'), 1),
        ("reboot cru noutro comando", _views(GOOD, GOOD,
            '<COMMAND name="x"><ACTION>sync &amp;&amp; reboot -f</ACTION></COMMAND>'), 1),
        ("systemctl reboot", _views(GOOD, GOOD,
            '<COMMAND name="x"><ACTION>sudo systemctl --no-block reboot</ACTION></COMMAND>'), 1),
        ("shutdown -r", _views(GOOD, GOOD,
            '<COMMAND name="x"><ACTION>shutdown -h -r now</ACTION></COMMAND>'), 1),
        ("init 6", _views(GOOD, GOOD,
            '<COMMAND name="x"><ACTION>init 6</ACTION></COMMAND>'), 1),
        ("nomes parecidos nao casam", _views(GOOD, GOOD,
            '<COMMAND name="x"><ACTION>tertoos-cli reboot_hw-status; cat /var/log/rebooted</ACTION></COMMAND>'), 0),
    ]
    bad = 0
    for label, tree, want in cases:
        got = check_trees([tree])
        if len(got) != want:
            bad += 1
            print(f"FAIL self-test '{label}': esperava {want} erro(s), veio {len(got)}: {got}")
    if bad == 0:
        print(f"OK self-test: {len(cases)} casos")
    return bad == 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--xml", action="append", help="arquivo XML (repetivel)")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    ok = self_test()
    if args.self_test:
        return 0 if ok else 1

    paths = args.xml or default_paths()
    errors = check_trees(load(paths))
    for e in errors:
        print("FAIL", e)
    if not errors:
        print(f"OK reboot guard: {len(paths)} arquivos, exec-view e privileged-view protegidas")
    return 0 if (ok and not errors) else 1


if __name__ == "__main__":
    sys.exit(main())
