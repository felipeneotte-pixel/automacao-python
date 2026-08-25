# -*- coding: utf-8 -*-
"""
Automação de B.Os - MVP local
Felipe - projeto de organização de documentos.

Uso:
1) Execute: python Automacao_BOs.py
2) O programa usa por padrão:
   Área de Trabalho/DIGITALIZAÇÃO
3) Selecione as pastas de destino na aba Configurações.
4) Clique em "ANALISAR".
5) Revise os resultados.
6) Clique em "PROCESSAR".

IMPORTANTE:
- Esta versão é um MVP para testes com PDFs reais.
- Ela NÃO altera as pastas reais "26 - TG"; apenas consulta e copia arquivos delas.
- Em caso de OP manuscrita não identificada, pede confirmação na interface.
"""

import os, re, shutil, json, threading
from pathlib import Path
from collections import defaultdict
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

try:
    from pypdf import PdfReader
except Exception:
    PdfReader = None

APP_NAME = "Automação de B.Os"
DEFAULT_DESKTOP = Path.home() / "Desktop"
if not DEFAULT_DESKTOP.exists():
    DEFAULT_DESKTOP = Path.home() / "Área de Trabalho"

CONFIG_FILE = Path.home() / ".automacao_bos_config.json"

DEFAULT_CONFIG = {
    "input": str(DEFAULT_DESKTOP / "DIGITALIZAÇÃO"),
    "output": str(DEFAULT_DESKTOP / "PROCESSADOS"),
    "ready": str(DEFAULT_DESKTOP / "PRONTOS PRA FAZER"),
    "mercadoria": str(DEFAULT_DESKTOP / "MERCADORIA"),
    "vehicle": str(DEFAULT_DESKTOP / "MERCADORIA E VEICULO"),
}

def load_config():
    try:
        if CONFIG_FILE.exists():
            d = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            return {**DEFAULT_CONFIG, **d}
    except Exception:
        pass
    return DEFAULT_CONFIG.copy()

def save_config(cfg):
    CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

def normalize(s):
    return re.sub(r"\s+", " ", s or "").strip()

def read_pdf_text(path):
    if PdfReader is None:
        return ""
    try:
        reader = PdfReader(str(path))
        parts = []
        for page in reader.pages:
            try:
                parts.append(page.extract_text() or "")
            except Exception:
                pass
        return "\n".join(parts)
    except Exception:
        return ""

def find_tgs(text):
    # Aceita TG 36780, TG36780, T.G. 36780 etc.
    vals = []
    for m in re.finditer(r"\bTG\s*[-:]?\s*(\d{3,})\b", text or "", re.I):
        n = m.group(1)
        if n not in vals:
            vals.append(n)
    return vals

def find_ops(text):
    vals = []
    patterns = [
        r"\bOP\s*[:\-]?\s*(\d{4,})\b",
        r"\bO\.?\s*P\.?\s*[:\-]?\s*(\d{4,})\b",
    ]
    for pat in patterns:
        for m in re.finditer(pat, text or "", re.I):
            n = m.group(1)
            if n not in vals:
                vals.append(n)
    return vals

def has_rev(text):
    return bool(re.search(r"\bREV\b|\bREV\s*[:\-]", text or "", re.I))

def classify_name(path):
    n = normalize(path.stem).upper()
    if "RELAÇÃO DE MERCADORIA" in n or "RELACAO DE MERCADORIA" in n:
        return "relacao"
    if "DOCUMENTO DE ORIGEM" in n or "DOCUMENTO DE ORIGEM" in n:
        return "origem"
    if "LAUDO" in n:
        return "laudo"
    if "FTMA" in n:
        return "ftma"
    if "VISTORIA" in n:
        return "vistoria"
    if "FOTO" in n or "FOTOGRAF" in n:
        return "foto"
    return "outro"

def find_tg_folder(base_dir, tg):
    target = f"26 - {tg}"
    p = base_dir / target
    if p.exists() and p.is_dir():
        return p
    # busca exata dentro da pasta-base
    if base_dir.exists():
        for x in base_dir.iterdir():
            if x.is_dir() and x.name.strip() == target:
                return x
    return None

def unique_path(folder, filename):
    p = folder / filename
    if not p.exists():
        return p
    stem, ext = p.stem, p.suffix
    i = 2
    while True:
        q = folder / f"{stem} ({i}){ext}"
        if not q.exists():
            return q
        i += 1

class App:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_NAME)
        self.root.geometry("1120x720")
        self.root.minsize(900, 600)
        self.cfg = load_config()
        self.analysis = None
        self.build_ui()

    def build_ui(self):
        top = ttk.Frame(self.root, padding=12)
        top.pack(fill="x")
        ttk.Label(top, text="AUTOMAÇÃO DE B.Os", font=("Segoe UI", 18, "bold")).pack(side="left")
        ttk.Button(top, text="Configurações", command=self.config_window).pack(side="right")
        ttk.Button(top, text="Abrir DIGITALIZAÇÃO", command=self.open_input).pack(side="right", padx=8)

        nb = ttk.Notebook(self.root)
        nb.pack(fill="both", expand=True, padx=12, pady=(0,12))

        self.tab_summary = ttk.Frame(nb, padding=10)
        self.tab_details = ttk.Frame(nb, padding=10)
        self.tab_log = ttk.Frame(nb, padding=10)
        nb.add(self.tab_summary, text="Resumo")
        nb.add(self.tab_details, text="Conferência")
        nb.add(self.tab_log, text="Log")

        self.summary = tk.Text(self.tab_summary, wrap="word", font=("Consolas", 11))
        self.summary.pack(fill="both", expand=True)

        cols = ("OP","TG","REV","LAUDO","FTMA","DESTINO","STATUS")
        self.tree = ttk.Treeview(self.tab_details, columns=cols, show="headings")
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=120 if c != "STATUS" else 260)
        self.tree.pack(fill="both", expand=True)

        self.log = tk.Text(self.tab_log, wrap="word", font=("Consolas", 10))
        self.log.pack(fill="both", expand=True)

        bottom = ttk.Frame(self.root, padding=(12,0,12,12))
        bottom.pack(fill="x")
        self.progress = ttk.Progressbar(bottom, mode="determinate")
        self.progress.pack(fill="x", pady=(0,8))
        ttk.Button(bottom, text="ANALISAR", command=self.start_analysis).pack(side="left")
        ttk.Button(bottom, text="PROCESSAR", command=self.process).pack(side="left", padx=8)
        ttk.Button(bottom, text="Limpar", command=self.clear).pack(side="left")
        ttk.Label(bottom, textvariable=tk.StringVar(value="")).pack(side="right")

        self.write_summary("Pronto.\n\nColoque os PDFs em:\n" + self.cfg["input"] +
                           "\n\nDepois clique em ANALISAR.")

    def write_summary(self, text):
        self.summary.delete("1.0", "end")
        self.summary.insert("end", text)

    def log_msg(self, text):
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.root.update_idletasks()

    def open_input(self):
        p = Path(self.cfg["input"])
        p.mkdir(parents=True, exist_ok=True)
        os.startfile(str(p)) if os.name == "nt" else os.system(f'xdg-open "{p}"')

    def clear(self):
        self.tree.delete(*self.tree.get_children())
        self.summary.delete("1.0", "end")
        self.log.delete("1.0", "end")
        self.analysis = None

    def config_window(self):
        w = tk.Toplevel(self.root)
        w.title("Configurações")
        w.geometry("780x330")
        vars_ = {}
        labels = [
            ("input","DIGITALIZAÇÃO"),
            ("output","PROCESSADOS"),
            ("ready","PRONTOS PRA FAZER"),
            ("mercadoria","MERCADORIA"),
            ("vehicle","MERCADORIA E VEICULO"),
        ]
        for i,(key,label) in enumerate(labels):
            ttk.Label(w, text=label).grid(row=i, column=0, padx=10, pady=10, sticky="w")
            v = tk.StringVar(value=self.cfg[key]); vars_[key]=v
            ttk.Entry(w, textvariable=v, width=70).grid(row=i, column=1, padx=5, pady=10)
            ttk.Button(w, text="Selecionar", command=lambda k=key: self.pick_folder(vars_[k])).grid(row=i,column=2,padx=5)
        ttk.Button(w, text="Salvar", command=lambda: self.save_cfg(vars_, w)).grid(row=5,column=1,pady=15)

    def pick_folder(self, var):
        p = filedialog.askdirectory()
        if p:
            var.set(p)

    def save_cfg(self, vars_, w):
        self.cfg = {k:v.get() for k,v in vars_.items()}
        save_config(self.cfg)
        w.destroy()
        self.write_summary("Configurações salvas.\n\nEntrada:\n" + self.cfg["input"])

    def extract_inventory(self):
        input_dir = Path(self.cfg["input"])
        files = [p for p in input_dir.glob("*.pdf") if p.is_file()]
        inventory = []
        for p in files:
            text = read_pdf_text(p)
            typ = classify_name(p)
            tgs = find_tgs(text)
            ops = find_ops(text)
            inventory.append({"path":p, "text":text, "type":typ, "tgs":tgs, "ops":ops, "rev":has_rev(text)})
        return inventory

    def start_analysis(self):
        threading.Thread(target=self.analyze, daemon=True).start()

    def analyze(self):
        try:
            self.root.after(0, lambda: self.progress.config(mode="indeterminate"))
            self.root.after(0, self.progress.start)
            self.root.after(0, lambda: self.log_msg("Iniciando análise..."))
            inv = self.extract_inventory()
            result = self.build_analysis(inv)
            self.analysis = result
            self.root.after(0, lambda: self.progress.stop())
            self.root.after(0, lambda: self.progress.config(mode="determinate", value=100))
            self.root.after(0, self.render_analysis)
        except Exception as e:
            self.root.after(0, self.progress.stop)
            self.root.after(0, lambda: messagebox.showerror("Erro", str(e)))

    def build_analysis(self, inv):
        groups = defaultdict(lambda: {"tgs": set(), "relacoes": [], "origens": [], "rev_tgs": set()})
        unknown_origins = []
        rels = [x for x in inv if x["type"] == "relacao"]
        origins = [x for x in inv if x["type"] == "origem"]

        for x in rels:
            if not x["ops"]:
                self.log_msg(f"OP não identificada na Relação: {x['path'].name}")
                continue
            op = x["ops"][0]
            if not x["tgs"]:
                self.log_msg(f"TG não identificado na Relação: {x['path'].name}")
                continue
            g = groups[op]
            g["tgs"].update(x["tgs"])
            g["relacoes"].append(x)
            if x["rev"]:
                g["rev_tgs"].update(x["tgs"])

        # Relaciona origens automaticamente; se não houver OP, pede ao usuário na interface.
        for x in origins:
            if x["ops"]:
                for op in x["ops"][:1]:
                    if op in groups:
                        groups[op]["origens"].append(x)
                    else:
                        unknown_origins.append(x)
            else:
                unknown_origins.append(x)

        if unknown_origins:
            self.root.after(0, lambda: self.ask_unknown_origins(unknown_origins, groups))

        return {"groups":groups, "inventory":inv, "unknown_origins":unknown_origins, "needs_manual": bool(unknown_origins)}

    def ask_unknown_origins(self, unknown, groups):
        ops = sorted(groups.keys())
        for x in unknown:
            if not ops:
                break
            msg = f"Documento de Origem sem OP identificada:\n\n{x['path'].name}\n\nSelecione/digite a OP:"
            w = tk.Toplevel(self.root)
            w.title("Confirmar OP")
            w.geometry("500x220")
            ttk.Label(w, text=msg, justify="left").pack(padx=15,pady=15)
            var = tk.StringVar(value=ops[0])
            cb = ttk.Combobox(w, textvariable=var, values=ops, width=35)
            cb.pack(pady=5)
            done = {"ok":False}
            def confirm():
                op = var.get().strip()
                if op not in groups:
                    messagebox.showwarning("OP inválida","Escolha uma OP existente.")
                    return
                groups[op]["origens"].append(x)
                done["ok"]=True
                w.destroy()
                self.render_analysis()
            ttk.Button(w, text="CONFIRMAR", command=confirm).pack(pady=12)
            w.transient(self.root); w.grab_set(); self.root.wait_window(w)

    def inspect_real_folder(self, tg):
        # Procura documentos na pasta real 26 - TG. Não altera nada.
        input_dir = Path(self.cfg["input"]).parent
        folder = find_tg_folder(input_dir, tg)
        found = {"laudo":[], "ftma":[], "foto":[], "vistoria":[], "outro":[]}
        if not folder:
            return found
        for p in folder.glob("*.pdf"):
            typ = classify_name(p)
            found.setdefault(typ, []).append(p)
        return found

    def decide_group(self, op, g):
        has_group_rev = bool(g["rev_tgs"])
        missing = []
        # A verificação é por grupo; documentos existentes nas pastas reais são considerados.
        for tg in sorted(g["tgs"]):
            docs = self.inspect_real_folder(tg)
            if has_group_rev:
                laudo = bool(docs["laudo"])
                ftma = bool(docs["ftma"])
                if not laudo: missing.append(("LAUDO", tg))
                if not ftma: missing.append(("FTMA", tg))
            else:
                ftma = bool(docs["ftma"])
                if not ftma: missing.append(("FTMA", tg))
        if not missing:
            return "PRONTOS PRA FAZER", ""
        miss_types = set(x[0] for x in missing)
        if has_group_rev:
            if miss_types == {"LAUDO","FTMA"}:
                return "MERCADORIA E VEICULO", "AGUARDANDO LAUDO E FTMA"
            if "LAUDO" in miss_types:
                return "MERCADORIA E VEICULO", "AGUARDANDO LAUDO"
            return "MERCADORIA E VEICULO", "AGUARDANDO FTMA"
        return "MERCADORIA", "AGUARDANDO FTMA"

    def render_analysis(self):
        self.tree.delete(*self.tree.get_children())
        if not self.analysis:
            return
        groups = self.analysis["groups"]
        summary_lines = [f"OPs encontradas: {len(groups)}", ""]
        for op,g in sorted(groups.items()):
            dest,suf = self.decide_group(op,g)
            summary_lines.append(f"OP {op} | TGs: {', '.join(sorted(g['tgs']))} | REV no grupo: {'SIM' if g['rev_tgs'] else 'NÃO'} | {dest}" + (f" | {suf}" if suf else ""))
            for tg in sorted(g["tgs"]):
                docs = self.inspect_real_folder(tg)
                la = bool(docs["laudo"])
                ft = bool(docs["ftma"])
                rev = tg in g["rev_tgs"]
                status = "OK" if ((has_rev := bool(g["rev_tgs"])) and la and ft) or (not has_rev and ft) else "PENDENTE"
                self.tree.insert("", "end", values=(op,tg,"SIM" if rev else "NÃO","SIM" if la else "NÃO","SIM" if ft else "NÃO",dest,status))
        self.write_summary("\n".join(summary_lines))

    def process(self):
        if not self.analysis:
            messagebox.showwarning("Analisar primeiro","Clique em ANALISAR antes de processar.")
            return
        if self.analysis.get("needs_manual"):
            messagebox.showwarning("Confirmação pendente","Ainda existem Documentos de Origem sem OP confirmada.")
            return
        if not messagebox.askyesno("Confirmar processamento","O programa vai criar as pastas finais e copiar/mover os documentos necessários. Continuar?"):
            return
        try:
            self.do_process()
        except Exception as e:
            messagebox.showerror("Erro", str(e))

    def do_process(self):
        base = Path(self.cfg["input"]).parent
        output = Path(self.cfg["output"])
        output.mkdir(parents=True, exist_ok=True)
        for op,g in self.analysis["groups"].items():
            dest, suffix = self.decide_group(op,g)
            dest_root = Path(self.cfg["ready"] if dest=="PRONTOS PRA FAZER" else self.cfg["mercadoria"] if dest=="MERCADORIA" else self.cfg["vehicle"])
            dest_root.mkdir(parents=True, exist_ok=True)
            group_name = f"OP {op}"
            if suffix:
                group_name += f" - {suffix}"
            group_dir = output / group_name
            group_dir.mkdir(parents=True, exist_ok=True)

            # Relações
            for x in g["relacoes"]:
                for tg in x["tgs"]:
                    tgdir = group_dir / f"26 - {tg}"
                    tgdir.mkdir(exist_ok=True)
                    target = tgdir / "RELAÇÃO DE MERCADORIA.pdf"
                    if not target.exists():
                        shutil.copy2(x["path"], target)

            # Documentos de origem
            for x in g["origens"]:
                for tg in g["tgs"]:
                    tgdir = group_dir / f"26 - {tg}"
                    tgdir.mkdir(exist_ok=True)
                    target = tgdir / "DOCUMENTO DE ORIGEM.pdf"
                    if not target.exists():
                        shutil.copy2(x["path"], target)

            # Copiar documentos das pastas reais.
            for tg in g["tgs"]:
                tgdir = group_dir / f"26 - {tg}"
                docs = self.inspect_real_folder(tg)
                for typ in ["laudo","ftma","foto","vistoria","outro"]:
                    for src in docs.get(typ, []):
                        target = tgdir / src.name
                        if not target.exists():
                            shutil.copy2(src, target)

            # Move a pasta de grupo para o destino final.
            final_dir = unique_path(dest_root, group_dir.name)
            shutil.move(str(group_dir), str(final_dir))

            # Só depois de todas as cópias: remover arquivos novos da digitalização
            # que foram efetivamente incorporados, mantendo os documentos reais intactos.
            used = set()
            for x in g["relacoes"] + g["origens"]:
                used.add(x["path"])
            for p in used:
                try:
                    if p.exists():
                        p.unlink()
                except Exception as e:
                    self.log_msg(f"Não foi possível remover {p.name}: {e}")

            self.log_msg(f"Processado OP {op} -> {dest_root}")
        messagebox.showinfo("Concluído","Processamento concluído.\n\nAs pastas reais 26 - TG não foram alteradas.")

if __name__ == "__main__":
    root = tk.Tk()
    try:
        ttk.Style().theme_use("clam")
    except Exception:
        pass
    App(root)
    root.mainloop()
