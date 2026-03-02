"""
web_app.py — Stage-Aware Regulatory Advisor: Professional Web Interface
Premium consulting memo aesthetic. Guided 4-step intake. Print-to-PDF memo output.

Usage:
    python3 web_app.py   →  http://localhost:8000
"""

import os, sys, json, uuid, asyncio
from pathlib import Path
from datetime import datetime, date

project_root = Path(__file__).parent
env_file = project_root / ".env"
if env_file.exists():
    with open(env_file) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip(), v.strip())

sys.path.insert(0, str(project_root / "tools"))
import warnings; warnings.filterwarnings("ignore")

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

app = FastAPI(title="RegAdvisor", docs_url=None, redoc_url=None)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

API_KEY = os.environ.get("LLM_API_KEY", "")
MODEL   = os.environ.get("LLM_MODEL", "gemini-2.5-flash")
TMP     = project_root / ".tmp"
TMP.mkdir(exist_ok=True)


HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>RegAdvisor — Regulatory Advisory Memorandum</title>
<meta name="description" content="Stage-aware regulatory advisor for MedTech companies navigating EU MDR and Swiss MedDO."/>
<link rel="preconnect" href="https://fonts.googleapis.com"/>
<link href="https://fonts.googleapis.com/css2?family=Inter:ital,wght@0,300;0,400;0,500;0,600;0,700;1,400&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet"/>
<style>
/* ─── Reset & Tokens ─────────────────────────────────────────── */
*{box-sizing:border-box;margin:0;padding:0}
:root{
  --page:#F4F6FA;
  --white:#FFFFFF;
  --navy-900:#0A1628;
  --navy-700:#1D3461;
  --navy-500:#2E5197;
  --navy-200:#C1CDE8;
  --navy-100:#E8EEF8;
  --navy-50:#F2F5FC;
  --text:#0D1117;
  --text-2:#374151;
  --text-3:#6B7280;
  --border:#DDE3EF;
  --border-strong:#B8C4DC;
  --crit:#B91C1C;
  --crit-bg:#FEF2F2;
  --crit-border:#FECACA;
  --high:#C2410C;
  --high-bg:#FFF7ED;
  --high-border:#FED7AA;
  --med:#92400E;
  --med-bg:#FFFBEB;
  --med-border:#FDE68A;
  --low:#065F46;
  --low-bg:#ECFDF5;
  --low-border:#A7F3D0;
  --r:8px;
  --r-sm:5px;
}
html{scroll-behavior:smooth}
body{font-family:'Inter',sans-serif;background:var(--page);color:var(--text);min-height:100vh;-webkit-font-smoothing:antialiased}

/* ─── Shell Layout ───────────────────────────────────────────── */
.shell{display:flex;flex-direction:column;min-height:100vh}

/* ─── Top bar ────────────────────────────────────────────────── */
.topbar{
  background:var(--navy-900);
  display:flex;align-items:center;justify-content:space-between;
  padding:0 40px;height:56px;
  position:sticky;top:0;z-index:100;
}
.topbar-logo{display:flex;align-items:center;gap:12px}
.topbar-wordmark{font-size:14px;font-weight:700;color:#fff;letter-spacing:0.04em}
.topbar-rule{width:1px;height:16px;background:rgba(255,255,255,0.2)}
.topbar-sub{font-size:12px;color:rgba(255,255,255,0.5);font-weight:400}
.topbar-badge{
  font-size:10px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;
  color:rgba(255,255,255,0.6);border:1px solid rgba(255,255,255,0.15);
  border-radius:100px;padding:3px 10px;
}

/* ─── Intake ─────────────────────────────────────────────────── */
.intake-wrap{flex:1;display:flex;align-items:flex-start;justify-content:center;padding:48px 24px 80px}
.intake-card{width:100%;max-width:680px}

.intake-header{margin-bottom:36px}
.intake-eyebrow{
  font-size:11px;font-weight:700;letter-spacing:0.1em;text-transform:uppercase;
  color:var(--navy-500);margin-bottom:10px
}
.intake-title{font-size:28px;font-weight:700;color:var(--navy-900);line-height:1.2;margin-bottom:10px}
.intake-desc{font-size:15px;color:var(--text-3);line-height:1.6;max-width:520px}

/* Progress bar */
.progress-wrap{margin-bottom:32px}
.step-labels{display:flex;justify-content:space-between;margin-bottom:8px}
.step-label-item{font-size:11px;font-weight:600;color:var(--text-3);text-transform:uppercase;letter-spacing:0.06em;flex:1;text-align:center}
.step-label-item.active{color:var(--navy-500)}
.step-label-item.done{color:var(--navy-700)}
.progress-track{height:3px;background:var(--border);border-radius:2px;position:relative;overflow:hidden}
.progress-fill{height:100%;background:var(--navy-500);border-radius:2px;transition:width 0.4s ease}

/* Step sections */
.step{display:none}
.step.active{display:block;animation:fadein 0.25s ease}
@keyframes fadein{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:translateY(0)}}

.field-label{
  font-size:12px;font-weight:700;letter-spacing:0.07em;text-transform:uppercase;
  color:var(--navy-700);margin-bottom:12px;display:block
}
.field-hint{font-size:13px;color:var(--text-3);margin-top:-8px;margin-bottom:14px;line-height:1.5}

/* Text input */
.field-input{
  width:100%;padding:11px 14px;border:1.5px solid var(--border);border-radius:var(--r);
  font-family:inherit;font-size:15px;color:var(--text);background:var(--white);
  outline:none;transition:border-color 0.2s
}
.field-input:focus{border-color:var(--navy-500)}

/* Pill selectors — market, class, ai */
.pill-group{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:4px}
.pill{
  padding:8px 18px;border:1.5px solid var(--border);border-radius:100px;
  font-size:13px;font-weight:500;color:var(--text-2);background:var(--white);
  cursor:pointer;transition:all 0.15s;user-select:none
}
.pill:hover{border-color:var(--navy-200);color:var(--navy-700);background:var(--navy-50)}
.pill.selected{border-color:var(--navy-500);background:var(--navy-100);color:var(--navy-700);font-weight:600}

/* Stage cards */
.stage-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:10px;margin-bottom:4px}
.stage-card{
  border:1.5px solid var(--border);border-radius:var(--r);
  padding:16px 18px;cursor:pointer;background:var(--white);
  transition:all 0.15s;text-align:left
}
.stage-card:hover{border-color:var(--navy-200);background:var(--navy-50)}
.stage-card.selected{border-color:var(--navy-500);background:var(--navy-100)}
.stage-icon{font-size:20px;margin-bottom:8px;display:block}
.stage-name{font-size:13px;font-weight:700;color:var(--navy-900);margin-bottom:3px}
.stage-desc{font-size:11px;color:var(--text-3);line-height:1.4}

/* Textarea */
.field-textarea{
  width:100%;min-height:140px;padding:12px 14px;
  border:1.5px solid var(--border);border-radius:var(--r);
  font-family:inherit;font-size:14px;line-height:1.7;color:var(--text);
  background:var(--white);outline:none;resize:vertical;transition:border-color 0.2s
}
.field-textarea:focus{border-color:var(--navy-500)}

/* Nav buttons */
.step-nav{display:flex;align-items:center;justify-content:space-between;margin-top:28px}
.btn-back{
  font-family:inherit;font-size:13px;font-weight:500;color:var(--text-3);
  background:transparent;border:1.5px solid var(--border);border-radius:var(--r-sm);
  padding:9px 20px;cursor:pointer;transition:all 0.15s
}
.btn-back:hover{border-color:var(--border-strong);color:var(--text-2)}
.btn-next{
  font-family:inherit;font-size:14px;font-weight:600;
  background:var(--navy-700);color:#fff;
  border:none;border-radius:var(--r-sm);
  padding:10px 28px;cursor:pointer;transition:background 0.15s
}
.btn-next:hover{background:var(--navy-900)}
.btn-next:disabled{opacity:0.5;cursor:not-allowed}
.btn-submit{
  font-family:inherit;font-size:14px;font-weight:600;
  background:var(--navy-500);color:#fff;
  border:none;border-radius:var(--r-sm);
  padding:10px 28px;cursor:pointer;transition:background 0.15s;
  display:flex;align-items:center;gap:8px
}
.btn-submit:hover{background:var(--navy-700)}
.btn-submit:disabled{opacity:0.5;cursor:not-allowed}

/* Loading */
.loading-wrap{
  display:none;flex-direction:column;align-items:center;justify-content:center;
  padding:80px 24px;gap:24px;
}
.loading-wrap.visible{display:flex}
.loading-steps{display:flex;flex-direction:column;gap:10px;width:100%;max-width:360px}
.loading-step{
  display:flex;align-items:center;gap:12px;padding:12px 16px;border-radius:var(--r);
  border:1px solid var(--border);background:var(--white);
  font-size:13px;color:var(--text-3);transition:all 0.3s
}
.loading-step.active{border-color:var(--navy-200);color:var(--navy-700);background:var(--navy-50)}
.loading-step.done{border-color:var(--border);color:var(--text-3)}
.loading-step-icon{font-size:15px;width:20px;text-align:center;flex-shrink:0}
.spinner-sm{
  width:15px;height:15px;border:2px solid var(--navy-200);border-top-color:var(--navy-500);
  border-radius:50%;animation:spin 0.8s linear infinite;flex-shrink:0
}
@keyframes spin{to{transform:rotate(360deg)}}
.loading-title{font-size:17px;font-weight:600;color:var(--navy-900);text-align:center}
.loading-sub{font-size:13px;color:var(--text-3);text-align:center;max-width:320px;line-height:1.5}

/* ─── MEMO ───────────────────────────────────────────────────── */
#memo-wrap{display:none}
#memo-wrap.visible{display:block}

.memo-actions{
  display:flex;align-items:center;justify-content:space-between;
  max-width:760px;margin:0 auto;padding:16px 0 20px;flex-wrap:wrap;gap:10px
}
.memo-actions-left{font-size:12px;color:var(--text-3)}
.memo-actions-right{display:flex;gap:10px}
.action-btn{
  font-family:inherit;font-size:12px;font-weight:600;letter-spacing:0.03em;
  padding:8px 18px;border-radius:var(--r-sm);cursor:pointer;
  display:flex;align-items:center;gap:6px;transition:all 0.15s
}
.action-btn-outline{
  background:var(--white);border:1.5px solid var(--border);color:var(--text-2)
}
.action-btn-outline:hover{border-color:var(--border-strong);color:var(--text)}
.action-btn-navy{
  background:var(--navy-700);border:1.5px solid var(--navy-700);color:#fff
}
.action-btn-navy:hover{background:var(--navy-900);border-color:var(--navy-900)}

/* Memo Document */
.memo{
  background:var(--white);
  border:1px solid var(--border);border-radius:var(--r);
  max-width:760px;margin:0 auto 60px;
  padding:52px 60px;
}

/* Memo header */
.memo-masthead{
  display:flex;justify-content:space-between;align-items:flex-start;
  padding-bottom:24px;border-bottom:2px solid var(--navy-900);margin-bottom:28px
}
.memo-doc-type{
  font-size:11px;font-weight:800;letter-spacing:0.14em;text-transform:uppercase;
  color:var(--navy-700);margin-bottom:6px
}
.memo-title-large{font-size:22px;font-weight:700;color:var(--navy-900);letter-spacing:-0.01em}
.memo-logo-area{text-align:right}
.memo-logo-text{font-size:16px;font-weight:800;color:var(--navy-900);letter-spacing:-0.01em}
.memo-logo-sub{font-size:10px;color:var(--text-3);letter-spacing:0.06em;text-transform:uppercase;margin-top:2px}

/* Metadata block */
.memo-meta-grid{
  display:grid;grid-template-columns:120px 1fr 120px 1fr;
  gap:10px 0;padding:18px 0;border-bottom:1px solid var(--border);margin-bottom:28px
}
.meta-key{font-size:10px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;color:var(--text-3);padding:3px 0}
.meta-val{font-size:13px;font-weight:500;color:var(--text);padding:3px 0}
.meta-stage-badge{
  display:inline-flex;align-items:center;gap:5px;
  font-size:11px;font-weight:700;letter-spacing:0.04em;text-transform:uppercase;
  padding:2px 10px;border-radius:3px;border:1px solid var(--border)
}
.ms-idea{background:#F5F3FF;color:#5B21B6;border-color:#C4B5FD}
.ms-prototype{background:#EFF6FF;color:#1D4ED8;border-color:#BFDBFE}
.ms-clinical_trial{background:#FFF7ED;color:var(--high);border-color:var(--high-border)}
.ms-pre-submission{background:#FEFCE8;color:var(--med);border-color:var(--med-border)}
.ms-post-CE{background:#F0FDF4;color:var(--low);border-color:var(--low-border)}
.ms-post-swissdamed{background:var(--navy-100);color:var(--navy-700);border-color:var(--navy-200)}

/* Memo sections */
.memo-section{margin-bottom:32px}
.section-heading{
  display:flex;align-items:baseline;gap:12px;
  padding-bottom:8px;border-bottom:1px solid var(--border);margin-bottom:16px
}
.section-num{
  font-size:10px;font-weight:800;letter-spacing:0.1em;text-transform:uppercase;
  color:var(--navy-500);min-width:24px
}
.section-title{font-size:12px;font-weight:800;letter-spacing:0.09em;text-transform:uppercase;color:var(--navy-900)}

/* Summary text */
.memo-summary{font-size:15px;line-height:1.75;color:var(--text-2)}

/* Priority action box */
.action-box{
  border-left:3px solid var(--navy-500);
  background:var(--navy-50);
  border-radius:0 var(--r) var(--r) 0;
  padding:18px 22px;margin-bottom:12px
}
.action-label{font-size:10px;font-weight:800;letter-spacing:0.1em;text-transform:uppercase;color:var(--navy-500);margin-bottom:8px}
.action-text{font-size:15px;font-weight:600;color:var(--navy-900);line-height:1.5;margin-bottom:12px}
.action-citation{
  display:inline-flex;align-items:center;gap:7px;
  font-size:11px;font-family:'JetBrains Mono',monospace;font-weight:500;
  color:var(--navy-700);background:var(--white);border:1px solid var(--navy-200);
  border-radius:var(--r-sm);padding:5px 11px;margin-bottom:12px
}
.action-rationale{font-size:13px;color:var(--text-2);line-height:1.6}

/* Risk table */
.risk-table{width:100%;border-collapse:collapse}
.risk-row{border-bottom:1px solid var(--border)}
.risk-row:last-child{border-bottom:none}
.risk-row td{padding:11px 8px;vertical-align:top}
.risk-sev-cell{width:90px;padding-right:12px}
.sev-tag{
  display:inline-block;font-size:9px;font-weight:800;letter-spacing:0.08em;
  text-transform:uppercase;padding:3px 8px;border-radius:3px
}
.sev-CRITICAL{background:var(--crit-bg);color:var(--crit);border:1px solid var(--crit-border)}
.sev-HIGH    {background:var(--high-bg);color:var(--high);border:1px solid var(--high-border)}
.sev-MEDIUM  {background:var(--med-bg); color:var(--med); border:1px solid var(--med-border)}
.sev-LOW     {background:var(--low-bg); color:var(--low); border:1px solid var(--low-border)}
.risk-flag-text{font-size:13px;color:var(--text);line-height:1.5}
.risk-citation{font-size:11px;font-family:'JetBrains Mono',monospace;color:var(--text-3);margin-top:3px}

/* Evidence */
.evidence-item{
  border-left:2px solid var(--navy-200);padding:8px 0 8px 14px;margin-bottom:10px
}
.evidence-ref{font-size:11px;font-weight:700;color:var(--navy-700);font-family:'JetBrains Mono',monospace;margin-bottom:4px}
.evidence-quote{font-size:13px;color:var(--text-2);font-style:italic;line-height:1.55}

/* Deferred list */
.deferred-list{list-style:none;display:flex;flex-direction:column;gap:6px}
.deferred-list li{
  display:flex;gap:10px;font-size:13px;color:var(--text-3);line-height:1.5;
  padding:7px 0;border-bottom:1px solid var(--border)
}
.deferred-list li:last-child{border-bottom:none}
.deferred-arrow{color:var(--navy-200);font-size:12px;flex-shrink:0;margin-top:1px}

/* Follow-up */
.followup-box{
  background:var(--navy-50);border:1px solid var(--navy-200);
  border-radius:var(--r-sm);padding:14px 18px
}
.followup-q{font-size:14px;color:var(--navy-900);line-height:1.6;font-style:italic}

/* Hard flags */
.hard-flag{
  display:flex;align-items:flex-start;gap:12px;
  background:var(--crit-bg);border:1px solid var(--crit-border);
  border-radius:var(--r-sm);padding:12px 16px;margin-bottom:10px;font-size:13px
}
.hard-flag-icon{font-size:15px;flex-shrink:0;margin-top:1px}
.hard-flag-text{color:var(--crit);line-height:1.5}
.hard-flag-text strong{font-weight:700}

/* Footer */
.memo-footer{
  padding-top:24px;border-top:1px solid var(--border);margin-top:32px
}
.memo-disclaimer{font-size:11px;color:var(--text-3);line-height:1.6;max-width:560px}

/* ─── Error ─────────────────────────────────────────────────── */
.error-box{
  background:var(--crit-bg);border:1px solid var(--crit-border);
  border-radius:var(--r);padding:20px 24px;max-width:600px;margin:0 auto;
  font-size:14px;color:var(--crit);line-height:1.5
}

/* ─── Print styles ───────────────────────────────────── */
@media print{
  body{background:#fff}
  .topbar,.memo-actions,.intake-wrap,.loading-wrap{display:none!important}
  #memo-wrap{display:block!important}
  .memo{border:none;padding:0;max-width:100%;box-shadow:none;margin:0}
  .memo-masthead{border-bottom:2px solid #000}
  @page{margin:20mm 18mm}
}

/* ─── Full-Page Split Layout ─────────────────────────────────────── */
.page-split{display:grid;grid-template-columns:1fr 1fr;flex:1}
.intake-panel{padding:48px 56px 80px;display:flex;align-items:flex-start;justify-content:center;background:var(--page);overflow-y:auto}
.intake-panel .intake-card{max-width:520px;width:100%}
.context-panel{background:var(--navy-900);padding:48px 56px;display:flex;align-items:flex-start;justify-content:center;overflow-y:auto}
.cp-inner{width:100%;max-width:420px}
.cp-eyebrow{font-size:10px;font-weight:700;letter-spacing:0.12em;text-transform:uppercase;color:rgba(255,255,255,0.35);margin-bottom:10px}
.cp-title{font-size:19px;font-weight:700;color:#fff;margin-bottom:20px;line-height:1.3}
.cp-checklist{list-style:none;display:flex;flex-direction:column;gap:9px;margin-bottom:36px}
.cp-checklist li{display:flex;align-items:flex-start;gap:11px;font-size:13px;color:rgba(255,255,255,0.65);line-height:1.5}
.cp-check{width:17px;height:17px;background:var(--navy-500);border-radius:3px;display:flex;align-items:center;justify-content:center;font-size:9px;color:#fff;flex-shrink:0;margin-top:1px}
.cp-divider{height:1px;background:rgba(255,255,255,0.08);margin:28px 0}
.cp-journey-title{font-size:10px;font-weight:700;letter-spacing:0.1em;text-transform:uppercase;color:rgba(255,255,255,0.35);margin-bottom:14px}
.cp-stages{display:flex;flex-direction:column}
.cp-stage{display:flex;align-items:flex-start;gap:14px;padding:9px 0}
.cp-stage-track{display:flex;flex-direction:column;align-items:center;width:10px;flex-shrink:0}
.cp-stage-dot{width:8px;height:8px;border-radius:50%;background:rgba(255,255,255,0.18);flex-shrink:0}
.cp-stage-dot.done{background:rgba(255,255,255,0.45)}
.cp-stage-dot.active{background:var(--navy-500);box-shadow:0 0 0 3px rgba(46,81,151,0.4)}
.cp-stage-line{width:1px;flex:1;min-height:14px;background:rgba(255,255,255,0.08);margin:3px 0}
.cp-stage-name{font-size:12px;font-weight:600;color:rgba(255,255,255,0.85);margin-bottom:1px}
.cp-stage-desc{font-size:11px;color:rgba(255,255,255,0.38);line-height:1.4}
.cp-deadline{background:rgba(185,28,28,0.15);border:1px solid rgba(185,28,28,0.3);border-radius:var(--r-sm);padding:14px 16px;margin-top:28px}
.cp-deadline-label{font-size:10px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;color:#F87171;margin-bottom:4px}
.cp-deadline-text{font-size:12px;color:rgba(255,255,255,0.65);line-height:1.5}

/* ─── Memo Full-Page Layout ──────────────────────────────────────── */
#memo-wrap.visible{display:flex;flex-direction:column;flex:1}
.memo-page-actions{display:flex;align-items:center;justify-content:space-between;padding:13px 40px;border-bottom:1px solid var(--border);background:var(--white);position:sticky;top:56px;z-index:50;flex-wrap:wrap;gap:10px}
.memo-grid{display:grid;grid-template-columns:1fr 260px;flex:1;align-items:flex-start}
.memo-col{padding:36px 40px 80px;min-width:0}
.memo{background:var(--white);border:1px solid var(--border);border-radius:var(--r);max-width:820px;padding:52px 60px}

/* ─── TOC Sidebar ────────────────────────────────────────────────── */
.toc-sidebar{padding:28px 20px 28px 0;position:sticky;top:calc(56px + 50px);height:calc(100vh - 56px - 50px);overflow-y:auto}
.toc-label{font-size:10px;font-weight:700;letter-spacing:0.1em;text-transform:uppercase;color:var(--text-3);margin-bottom:10px}
.toc-list{list-style:none;display:flex;flex-direction:column;gap:1px;margin-bottom:20px}
.toc-item a{display:block;font-size:12px;color:var(--text-3);text-decoration:none;padding:5px 8px;border-radius:var(--r-sm);transition:all 0.15s;border-left:2px solid transparent}
.toc-item a:hover{color:var(--navy-700);background:var(--navy-50);border-left-color:var(--navy-200)}
.toc-divider{height:1px;background:var(--border);margin:14px 0}
.toc-meta-label{font-size:10px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;color:var(--text-3);margin-bottom:8px}
.toc-meta-row{display:flex;justify-content:space-between;align-items:center;font-size:11px;padding:4px 0;border-bottom:1px solid var(--border);color:var(--text-3)}
.toc-meta-val{font-weight:600;color:var(--text-2);max-width:120px;text-align:right;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.toc-new-btn{display:block;font-family:inherit;font-size:12px;font-weight:600;color:var(--navy-700);background:var(--navy-50);border:1.5px solid var(--navy-200);border-radius:var(--r-sm);padding:8px 14px;cursor:pointer;text-align:center;transition:all 0.15s;width:100%;margin-top:14px}
.toc-new-btn:hover{background:var(--navy-100);border-color:var(--navy-500)}

/* ─── Clickable Citations ────────────────────────────────────────── */
.cite-btn{display:inline-flex;align-items:center;gap:7px;font-size:11px;font-family:'JetBrains Mono',monospace;font-weight:500;color:var(--navy-700);background:var(--white);border:1px solid var(--navy-200);border-radius:var(--r-sm);padding:5px 11px;margin-bottom:12px;cursor:pointer;transition:all 0.2s;text-align:left}
.cite-btn:hover{background:var(--navy-700);color:#fff;border-color:var(--navy-700);transform:translateY(-1px);box-shadow:0 4px 12px rgba(29,52,97,0.25)}
.cite-btn:hover .cite-arrow{opacity:1}
.cite-arrow{font-size:10px;opacity:0;transition:opacity 0.15s}
.risk-expand-btn{font-family:inherit;font-size:11px;font-weight:600;color:var(--navy-500);background:transparent;border:none;cursor:pointer;padding:3px 0 0;display:inline-flex;align-items:center;gap:4px;transition:color 0.15s}
.risk-expand-btn:hover{color:var(--navy-900)}
.evidence-ref-btn{font-size:11px;font-weight:700;color:var(--navy-700);font-family:'JetBrains Mono',monospace;margin-bottom:4px;background:transparent;border:none;cursor:pointer;padding:0;text-align:left;transition:all 0.15s;display:inline-flex;align-items:center;gap:5px}
.evidence-ref-btn:hover{color:var(--navy-500);text-decoration:underline}

/* ─── Drawer ─────────────────────────────────────────────────────── */
.drawer-overlay{display:none;position:fixed;inset:0;background:rgba(10,22,40,0.45);z-index:200;backdrop-filter:blur(3px)}
.drawer-overlay.open{display:block}
.drawer{position:fixed;top:0;right:0;height:100vh;width:480px;max-width:100vw;background:var(--white);z-index:201;transform:translateX(100%);transition:transform 0.32s cubic-bezier(0.4,0,0.2,1);display:flex;flex-direction:column;box-shadow:-8px 0 48px rgba(0,0,0,0.18)}
.drawer.open{transform:translateX(0)}
.drawer-hdr{padding:20px 24px;border-bottom:1px solid var(--border);display:flex;align-items:flex-start;justify-content:space-between;gap:12px;flex-shrink:0;background:var(--navy-900)}
.drawer-citation-lbl{font-size:10px;font-family:'JetBrains Mono',monospace;font-weight:500;color:rgba(255,255,255,0.45);margin-bottom:4px;letter-spacing:0.03em}
.drawer-heading{font-size:15px;font-weight:700;color:#fff;line-height:1.3}
.drawer-close{background:rgba(255,255,255,0.1);border:none;color:rgba(255,255,255,0.65);width:30px;height:30px;border-radius:50%;font-size:18px;cursor:pointer;display:flex;align-items:center;justify-content:center;flex-shrink:0;transition:all 0.15s}
.drawer-close:hover{background:rgba(255,255,255,0.2);color:#fff}
.drawer-body{flex:1;overflow-y:auto;padding:20px;display:flex;flex-direction:column;gap:14px}
.drawer-summary{background:var(--navy-50);border:1px solid var(--navy-200);border-radius:var(--r-sm);padding:13px 16px;font-size:13px;color:var(--text-2);line-height:1.65;font-style:italic}
.step-card{border:1px solid var(--border);border-radius:var(--r);overflow:hidden;transition:box-shadow 0.15s}
.step-card:hover{box-shadow:0 2px 10px rgba(0,0,0,0.07)}
.step-card-hd{display:flex;align-items:flex-start;gap:12px;padding:13px 15px;background:var(--white);cursor:pointer;user-select:none}
.step-num{width:22px;height:22px;border-radius:50%;background:var(--navy-700);color:#fff;font-size:10px;font-weight:700;display:flex;align-items:center;justify-content:center;flex-shrink:0;margin-top:1px}
.step-title-text{font-size:13px;font-weight:600;color:var(--navy-900);line-height:1.4;flex:1}
.step-toggle{font-size:11px;color:var(--text-3);flex-shrink:0;margin-top:2px;transition:transform 0.2s}
.step-toggle.open{transform:rotate(180deg)}
.step-card-bd{padding:0 15px 13px 49px;display:none;border-top:1px solid var(--border);padding-top:12px}
.step-card-bd.open{display:block}
.step-detail{font-size:13px;color:var(--text-2);line-height:1.65;margin-bottom:10px}
.step-cite-tag{display:inline-flex;align-items:center;gap:5px;font-size:10px;font-family:'JetBrains Mono',monospace;font-weight:500;color:var(--navy-700);background:var(--navy-50);border:1px solid var(--navy-200);border-radius:3px;padding:3px 8px;margin-bottom:8px}
.step-done-box{font-size:11px;color:var(--low);background:var(--low-bg);border:1px solid var(--low-border);border-radius:3px;padding:6px 10px;line-height:1.5}
.step-done-lbl{font-weight:700;margin-right:3px}
.drawer-related{border-top:1px solid var(--border);padding-top:14px}
.drawer-rel-label{font-size:10px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;color:var(--text-3);margin-bottom:9px}
.drawer-rel-tags{display:flex;flex-wrap:wrap;gap:6px}
.rel-tag{font-size:11px;font-family:'JetBrains Mono',monospace;color:var(--navy-700);background:var(--navy-50);border:1px solid var(--navy-200);border-radius:3px;padding:3px 9px}
.drawer-loading{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;padding:48px 24px;text-align:center}
.drawer-spinner{width:34px;height:34px;border:3px solid var(--navy-200);border-top-color:var(--navy-500);border-radius:50%;animation:spin 0.9s linear infinite}
.drawer-loading-title{font-size:14px;font-weight:600;color:var(--navy-900)}
.drawer-loading-sub{font-size:12px;color:var(--text-3);line-height:1.5;max-width:260px}
.drawer-err{background:var(--crit-bg);border:1px solid var(--crit-border);border-radius:var(--r-sm);padding:14px;font-size:13px;color:var(--crit);line-height:1.5}

@media print{
  .drawer,.drawer-overlay,.toc-sidebar,.memo-page-actions{display:none!important}
  #memo-wrap{display:block!important}
  .memo-grid{display:block!important}
  .memo-col{padding:0!important}
  .memo{border:none;padding:0;max-width:100%;box-shadow:none;margin:0}
  body{background:#fff}
  .topbar{display:none!important}
}
@media(max-width:1100px){
  .memo-grid{grid-template-columns:1fr}
  .toc-sidebar{display:none}
}
@media(max-width:900px){
  .page-split{grid-template-columns:1fr}
  .context-panel{display:none}
}
@media(max-width:640px){
  .intake-panel{padding:28px 16px 60px}
  .topbar{padding:0 20px}
  .memo{padding:28px 20px}
  .memo-col{padding:16px}
  .drawer{width:100vw}
}
</style>
</head>
<body>
<div class="shell">

<!-- Top bar -->
<header class="topbar">
  <div class="topbar-logo">
    <span class="topbar-wordmark">RegAdvisor</span>
    <span class="topbar-rule"></span>
    <span class="topbar-sub">Stage-Aware Regulatory Intelligence</span>
  </div>
  <span class="topbar-badge">EU MDR · Swiss MedDO · AI Act</span>
</header>

<!-- Intake: two-column split -->
<div class="page-split" id="intake-wrap">
  <div class="intake-panel">
  <div class="intake-card">
    <div class="intake-header">
      <div class="intake-eyebrow">Regulatory Advisory</div>
      <h1 class="intake-title">Tell us about your situation</h1>
      <p class="intake-desc">Answer four short questions. We'll generate a one-page advisory memo with your specific next action, cited from EU MDR and Swiss MedDO.</p>
    </div>

    <!-- Progress -->
    <div class="progress-wrap">
      <div class="step-labels">
        <span class="step-label-item active" id="lbl1">Company</span>
        <span class="step-label-item" id="lbl2">Stage</span>
        <span class="step-label-item" id="lbl3">Device</span>
        <span class="step-label-item" id="lbl4">Situation</span>
      </div>
      <div class="progress-track"><div class="progress-fill" id="progress-fill" style="width:25%"></div></div>
    </div>

    <!-- Step 1: Company & Market -->
    <div class="step active" id="step-1">
      <div style="margin-bottom:22px">
        <label class="field-label">Company name</label>
        <input class="field-input" id="f-company" type="text" placeholder="e.g. Medika AG" autocomplete="organization"/>
      </div>
      <div>
        <label class="field-label">Target market</label>
        <p class="field-hint">Where do you intend to sell or operate?</p>
        <div class="pill-group">
          <button class="pill" data-group="market" data-val="EU" onclick="togglePill(this,'market')">🇪🇺 European Union</button>
          <button class="pill" data-group="market" data-val="CH" onclick="togglePill(this,'market')">🇨🇭 Switzerland</button>
          <button class="pill" data-group="market" data-val="CH+EU" onclick="togglePill(this,'market')">🇪🇺🇨🇭 Both</button>
        </div>
      </div>
      <div class="step-nav">
        <span></span>
        <button class="btn-next" onclick="nextStep(2)">Continue →</button>
      </div>
    </div>

    <!-- Step 2: Stage -->
    <div class="step" id="step-2">
      <label class="field-label">Where are you in the regulatory journey?</label>
      <p class="field-hint">Select the stage that best describes your company right now.</p>
      <div class="stage-grid">
        <button class="stage-card" data-val="idea" onclick="selectStage(this)">
          <span class="stage-icon">💡</span>
          <div class="stage-name">Idea / Concept</div>
          <div class="stage-desc">Product concept only. Nothing built yet.</div>
        </button>
        <button class="stage-card" data-val="prototype" onclick="selectStage(this)">
          <span class="stage-icon">🔧</span>
          <div class="stage-name">Prototype</div>
          <div class="stage-desc">Working device or software, no CE mark yet.</div>
        </button>
        <button class="stage-card" data-val="clinical_trial" onclick="selectStage(this)">
          <span class="stage-icon">🧪</span>
          <div class="stage-name">Clinical Trial</div>
          <div class="stage-desc">Running or planning a clinical investigation.</div>
        </button>
        <button class="stage-card" data-val="pre-submission" onclick="selectStage(this)">
          <span class="stage-icon">📋</span>
          <div class="stage-name">Pre-Submission</div>
          <div class="stage-desc">Assembling technical file, engaging Notified Body.</div>
        </button>
        <button class="stage-card" data-val="post-CE" onclick="selectStage(this)">
          <span class="stage-icon">✅</span>
          <div class="stage-name">Post CE Mark</div>
          <div class="stage-desc">CE obtained. Seeking Swiss market or next steps.</div>
        </button>
        <button class="stage-card" data-val="post-swissdamed" onclick="selectStage(this)">
          <span class="stage-icon">🇨🇭</span>
          <div class="stage-name">Post swissdamed</div>
          <div class="stage-desc">Registered in Switzerland, post-market phase.</div>
        </button>
      </div>
      <div class="step-nav">
        <button class="btn-back" onclick="goStep(1)">← Back</button>
        <button class="btn-next" onclick="nextStep(3)">Continue →</button>
      </div>
    </div>

    <!-- Step 3: Device -->
    <div class="step" id="step-3">
      <div style="margin-bottom:24px">
        <label class="field-label">Device / risk class</label>
        <p class="field-hint">If you already know your classification, select it. Otherwise choose "Not sure yet".</p>
        <div class="pill-group">
          <button class="pill" data-group="class" data-val="I" onclick="togglePill(this,'class')">Class I</button>
          <button class="pill" data-group="class" data-val="IIa" onclick="togglePill(this,'class')">Class IIa</button>
          <button class="pill" data-group="class" data-val="IIb" onclick="togglePill(this,'class')">Class IIb</button>
          <button class="pill" data-group="class" data-val="III" onclick="togglePill(this,'class')">Class III</button>
          <button class="pill selected" data-group="class" data-val="unknown" onclick="togglePill(this,'class')">Not sure yet</button>
        </div>
      </div>
      <div>
        <label class="field-label">Is your product AI-enabled or software-only?</label>
        <div class="pill-group">
          <button class="pill" data-group="ai" data-val="true" onclick="togglePill(this,'ai')">Yes — AI / Software</button>
          <button class="pill" data-group="ai" data-val="false" onclick="togglePill(this,'ai')">No — Hardware device</button>
          <button class="pill selected" data-group="ai" data-val="unknown" onclick="togglePill(this,'ai')">Not sure</button>
        </div>
      </div>
      <div class="step-nav">
        <button class="btn-back" onclick="goStep(2)">← Back</button>
        <button class="btn-next" onclick="nextStep(4)">Continue →</button>
      </div>
    </div>

    <!-- Step 4: Situation & email -->
    <div class="step" id="step-4">
      <div style="margin-bottom:20px">
        <label class="field-label">Describe your regulatory challenge</label>
        <p class="field-hint">What is the one question you are blocked on right now? Be specific — the more detail you give, the more precise your memo will be.</p>
        <textarea class="field-textarea" id="f-problem" placeholder="e.g. We have a working AI software prototype for ECG analysis and want to run a hospital pilot in Switzerland next quarter. We don't know what device class we fall under or whether we need swissdamed registration before the pilot..."></textarea>
      </div>
      <div>
        <label class="field-label">Your email <span style="font-weight:400;text-transform:none;letter-spacing:0;color:var(--text-3)">— optional, to receive your memo</span></label>
        <input class="field-input" id="f-email" type="email" placeholder="you@company.com"/>
      </div>
      <div class="step-nav">
        <button class="btn-back" onclick="goStep(3)">← Back</button>
        <button class="btn-submit" id="submit-btn" onclick="runAnalysis()">
          <span>Generate Memo</span>
          <span>→</span>
        </button>
      </div>
    </div>
  </div>
  </div><!-- /intake-panel -->

  <!-- Right: Context Panel -->
  <div class="context-panel">
    <div class="cp-inner">
      <div class="cp-eyebrow">What you get</div>
      <h2 class="cp-title">A one-page regulatory memo, cited from the source</h2>
      <ul class="cp-checklist">
        <li><span class="cp-check">✓</span>Your single highest-priority next action</li>
        <li><span class="cp-check">✓</span>Risk flags with CRITICAL → LOW severity ratings</li>
        <li><span class="cp-check">✓</span>Cited evidence from EU MDR 2017/745 &amp; Swiss MedDO</li>
        <li><span class="cp-check">✓</span>Items deferred — what NOT to worry about yet</li>
        <li><span class="cp-check">✓</span>Clickable citations → step-by-step drill-down</li>
      </ul>
      <div class="cp-divider"></div>
      <div class="cp-journey-title">Regulatory Journey</div>
      <div class="cp-stages">
        <div class="cp-stage">
          <div class="cp-stage-track"><div class="cp-stage-dot done"></div><div class="cp-stage-line"></div></div>
          <div><div class="cp-stage-name">💡 Idea / Concept</div><div class="cp-stage-desc">Classification, regulatory pathway</div></div>
        </div>
        <div class="cp-stage">
          <div class="cp-stage-track"><div class="cp-stage-dot active"></div><div class="cp-stage-line"></div></div>
          <div><div class="cp-stage-name">🔧 Prototype</div><div class="cp-stage-desc">Device class, conformity route, NB</div></div>
        </div>
        <div class="cp-stage">
          <div class="cp-stage-track"><div class="cp-stage-dot"></div><div class="cp-stage-line"></div></div>
          <div><div class="cp-stage-name">🧪 Clinical Trial</div><div class="cp-stage-desc">Investigation auth., PMCF, CER</div></div>
        </div>
        <div class="cp-stage">
          <div class="cp-stage-track"><div class="cp-stage-dot"></div><div class="cp-stage-line"></div></div>
          <div><div class="cp-stage-name">📋 Pre-Submission</div><div class="cp-stage-desc">Technical file, Notified Body</div></div>
        </div>
        <div class="cp-stage">
          <div class="cp-stage-track"><div class="cp-stage-dot"></div><div class="cp-stage-line"></div></div>
          <div><div class="cp-stage-name">✅ Post CE Mark</div><div class="cp-stage-desc">Swiss MRA, swissdamed</div></div>
        </div>
        <div class="cp-stage">
          <div class="cp-stage-track"><div class="cp-stage-dot"></div></div>
          <div><div class="cp-stage-name">🇨🇭 Post swissdamed</div><div class="cp-stage-desc">PMS, vigilance reporting</div></div>
        </div>
      </div>
      <div class="cp-deadline">
        <div class="cp-deadline-label">⚠ Upcoming Deadline</div>
        <div class="cp-deadline-text">swissdamed mandatory registration: <strong style="color:#fff">July 1, 2026</strong>. If you target the Swiss market, this applies to you.</div>
      </div>
    </div>
  </div><!-- /context-panel -->
</div><!-- /page-split -->

<!-- Loading -->
<div class="loading-wrap" id="loading-wrap">
  <div class="loading-title">Preparing your advisory memo</div>
  <div class="loading-sub">We are searching your regulatory documents and synthesising a cited response. This takes about 30 seconds.</div>
  <div class="loading-steps">
    <div class="loading-step" id="ls1">
      <span class="loading-step-icon">📋</span>
      <span>Parsing company context &amp; stage</span>
    </div>
    <div class="loading-step" id="ls2">
      <span class="loading-step-icon">📚</span>
      <span>Searching MDR &amp; Swiss MedDO documents</span>
    </div>
    <div class="loading-step" id="ls3">
      <span class="loading-step-icon">✍️</span>
      <span>Synthesising advisory response</span>
    </div>
  </div>
</div>

<!-- Memo output -->
<div id="memo-wrap">
  <div class="memo-page-actions">
    <span class="memo-actions-left" id="memo-session-label"></span>
    <div class="memo-actions-right">
      <button class="action-btn action-btn-outline" onclick="resetUI()">← New Analysis</button>
      <button class="action-btn action-btn-outline" id="email-btn" onclick="sendEmail()">✉ Send to Email</button>
      <button class="action-btn action-btn-navy" onclick="window.print()">🖨 Print / Save PDF</button>
    </div>
  </div>
  <div class="memo-grid">
    <div class="memo-col">
      <div class="memo" id="memo-doc"></div>
    </div>
    <aside class="toc-sidebar">
      <div id="toc-inner"></div>
    </aside>
  </div>
</div>

<!-- Drill-Down Drawer -->
<div class="drawer-overlay" id="drawer-overlay"></div>
<div class="drawer" id="drawer">
  <div class="drawer-hdr">
    <div>
      <div class="drawer-citation-lbl" id="drawer-citation-lbl">Regulatory Reference</div>
      <div class="drawer-heading" id="drawer-heading">Step-by-Step Action Plan</div>
    </div>
    <button class="drawer-close" id="drawer-close">×</button>
  </div>
  <div class="drawer-body" id="drawer-body"></div>
</div>

</div><!-- /shell -->

<script>
/* ── State ───────────────────────────────────────────────────── */
const state = {
  step: 1,
  company: '',
  market: null,
  stage: null,
  deviceClass: 'unknown',
  aiEnabled: 'unknown',
  problem: '',
  email: '',
};
let memoPlainText = '';
let currentIntake = null;

/* ── Escape helper ───────────────────────────────────────────── */
function esc(s){ return (s||'').replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/'/g,'&#39;'); }


/* ── Step navigation ─────────────────────────────────────────── */
function goStep(n){
  document.getElementById('step-' + state.step).classList.remove('active');
  state.step = n;
  document.getElementById('step-' + n).classList.add('active');
  updateProgress(n);
}

function updateProgress(n){
  const pct = {1:25,2:50,3:75,4:100}[n] || 25;
  document.getElementById('progress-fill').style.width = pct + '%';
  ['lbl1','lbl2','lbl3','lbl4'].forEach((id,i)=>{
    const el = document.getElementById(id);
    el.className = 'step-label-item' + (i+1 < n ? ' done' : i+1 === n ? ' active' : '');
  });
}

function nextStep(to){
  if(to === 2){
    state.company = document.getElementById('f-company').value.trim();
    if(!state.market){ alert('Please select a target market.'); return; }
  }
  if(to === 3){
    if(!state.stage){ alert('Please select your current stage.'); return; }
  }
  if(to === 4){
    // device/ai already in state
  }
  goStep(to);
}

/* ── Pill selector ───────────────────────────────────────────── */
function togglePill(el, group){
  document.querySelectorAll(`.pill[data-group="${group}"]`).forEach(p=>p.classList.remove('selected'));
  el.classList.add('selected');
  if(group === 'market') state.market = el.dataset.val;
  if(group === 'class')  state.deviceClass = el.dataset.val;
  if(group === 'ai')     state.aiEnabled = el.dataset.val;
}

function selectStage(el){
  document.querySelectorAll('.stage-card').forEach(c=>c.classList.remove('selected'));
  el.classList.add('selected');
  state.stage = el.dataset.val;
}

/* ── Analysis ────────────────────────────────────────────────── */
async function runAnalysis(){
  state.problem = document.getElementById('f-problem').value.trim();
  state.email   = document.getElementById('f-email').value.trim();
  if(!state.problem || state.problem.length < 20){
    alert('Please describe your regulatory challenge (at least a sentence).');
    return;
  }

  document.getElementById('submit-btn').disabled = true;
  document.getElementById('intake-wrap').style.display = 'none';
  document.getElementById('loading-wrap').className = 'loading-wrap visible';
  setLoadStep(1);

  try{
    const payload = {
      company_name: state.company || 'Company',
      market: state.market || 'EU',
      stage: state.stage || 'prototype',
      device_class: state.deviceClass,
      ai_enabled: state.aiEnabled,
      problem_text: state.problem,
      email: state.email,
    };

    const resp = await fetch('/analyze', {
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify(payload)
    });
    if(!resp.ok){ const e=await resp.json().catch(()=>({})); throw new Error(e.detail||'Analysis failed'); }

    const reader = resp.body.getReader();
    const dec    = new TextDecoder();
    let buf = '', result = null;

    while(true){
      const{done,value} = await reader.read();
      if(done) break;
      buf += dec.decode(value,{stream:true});
      const lines = buf.split('\n'); buf = lines.pop();
      for(const line of lines){
        if(!line.startsWith('data: ')) continue;
        const msg = JSON.parse(line.slice(6));
        if(msg.step) setLoadStep(msg.step);
        if(msg.result) result = msg.result;
        if(msg.error) throw new Error(msg.error);
      }
    }
    if(!result) throw new Error('No result received from server.');
    renderMemo(result);
  }catch(e){
    document.getElementById('loading-wrap').className = 'loading-wrap';
    document.getElementById('intake-wrap').style.display = '';
    document.getElementById('submit-btn').disabled = false;
    // Show error inside memo-doc — never wipe memo-wrap structure
    document.getElementById('memo-session-label').textContent = '';
    document.getElementById('memo-doc').innerHTML = `<div class="error-box">⚠️ ${e.message}</div>`;
    document.getElementById('memo-wrap').className = 'visible';
  }
}

function setLoadStep(n){
  ['ls1','ls2','ls3'].forEach((id,i)=>{
    const el = document.getElementById(id);
    const icon = el.querySelector('.loading-step-icon');
    if(i+1 < n){
      el.className = 'loading-step done';
      icon.textContent = '✓';
    } else if(i+1 === n){
      el.className = 'loading-step active';
      icon.innerHTML = '<div class="spinner-sm"></div>';
    } else {
      el.className = 'loading-step';
      icon.textContent = ['📋','📚','✍️'][i];
    }
  });
}

/* ── Memo render ─────────────────────────────────────────────── */
function stageLabel(s){
  return{idea:'Idea / Concept',prototype:'Prototype',clinical_trial:'Clinical Trial',
    'pre-submission':'Pre-Submission','post-CE':'Post CE Mark','post-swissdamed':'Post swissdamed'}[s]||s;
}
function sevClass(s){ return 'sev-'+(s||'LOW'); }
function riskRowClass(s){
  return{CRITICAL:'crit',HIGH:'high',MEDIUM:'med',LOW:'low'}[s]||'low';
}
function mktLabel(m){
  return{EU:'European Union (EU)',CH:'Switzerland (CH)','CH+EU':'EU + Switzerland'}[m]||m;
}
function formatDate(){
  return new Date().toLocaleDateString('en-GB',{day:'numeric',month:'long',year:'numeric'});
}

function renderMemo(data){
  document.getElementById('loading-wrap').className = 'loading-wrap';
  const {intake, response, session_id} = data;
  currentIntake = intake;
  const action   = response.immediate_next_action || {};
  const flags    = response.risk_flags || [];
  const evidence = response.supporting_evidence || [];
  const deferred = response.deferred_items || [];

  document.getElementById('memo-session-label').textContent = `Advisory Memo · Session ${session_id} · ${formatDate()}`;

  let hardFlagsHtml = '';
  if(intake.deadline_warning) hardFlagsHtml += `<div class="hard-flag"><span class="hard-flag-icon">⚠️</span><span class="hard-flag-text"><strong>DEADLINE — swissdamed:</strong> Mandatory registration by 1 July 2026. Less than 90 days remain.</span></div>`;
  if(intake.ch_rep_required)  hardFlagsHtml += `<div class="hard-flag"><span class="hard-flag-icon">🇨🇭</span><span class="hard-flag-text"><strong>CH REPRESENTATIVE REQUIRED</strong> — Non-Swiss manufacturer targeting CH market must designate a Swiss Authorised Representative (Swiss MedDO Art. 53).</span></div>`;

  const riskRows = flags.map(f=>`
    <tr class="risk-row">
      <td class="risk-sev-cell"><span class="sev-tag ${sevClass(f.severity)}">${f.severity}</span></td>
      <td>
        <div class="risk-flag-text">${f.flag}</div>
        <div class="risk-citation">→ ${f.citation}</div>
        ${f.citation ? `<button class="risk-expand-btn" onclick="openDrawer('${esc(f.citation)}','risk','${esc(f.flag)}')">↗ Drill down</button>` : ''}
      </td>
    </tr>`).join('');

  const evItems = evidence.map(e=>`
    <div class="evidence-item">
      ${e.article_or_section ? `<button class="evidence-ref-btn" onclick="openDrawer('${esc(e.article_or_section)}','evidence','${esc(e.excerpt)}')"> ${e.article_or_section} ↗</button>` : ''}
      <div class="evidence-quote">"${e.excerpt}"</div>
    </div>`).join('');

  const defItems = deferred.map(d=>`<li><span class="deferred-arrow">›</span>${d}</li>`).join('');
  const aiLabel = intake.ai_enabled===true||intake.ai_enabled==='true' ? 'Yes — AI/Software' : intake.ai_enabled===false||intake.ai_enabled==='false' ? 'No — Hardware' : 'Unknown';

  const html = `
    ${hardFlagsHtml}
    <div class="memo-masthead">
      <div><div class="memo-doc-type">Regulatory Advisory</div><div class="memo-title-large">Advisory Memorandum</div></div>
      <div class="memo-logo-area"><div class="memo-logo-text">RegAdvisor</div><div class="memo-logo-sub">MDR · Swiss MedDO · AI Act</div></div>
    </div>
    <div class="memo-meta-grid">
      <div class="meta-key">Prepared for</div><div class="meta-val">${intake.company_name||'Your Company'}</div>
      <div class="meta-key">Date</div><div class="meta-val">${formatDate()}</div>
      <div class="meta-key">Reference</div><div class="meta-val" style="font-family:'JetBrains Mono',monospace;font-size:12px">#${session_id}</div>
      <div class="meta-key">Market</div><div class="meta-val">${mktLabel(intake.target_market?.[0]||'EU')}</div>
      <div class="meta-key">Stage</div><div class="meta-val"><span class="meta-stage-badge ms-${intake.current_stage||'prototype'}">${stageLabel(intake.current_stage)}</span></div>
      <div class="meta-key">Device class</div><div class="meta-val">${(intake.known_device_class||'Unknown').toUpperCase()}</div>
      <div class="meta-key">AI / Software</div><div class="meta-val">${aiLabel}</div>
      <div class="meta-key">Prepared by</div><div class="meta-val">Stage-Aware Regulatory Advisor</div>
    </div>
    <div class="memo-section" id="s01">
      <div class="section-heading"><span class="section-num">01</span><span class="section-title">Executive Summary</span></div>
      <p class="memo-summary">${response.stage_summary||''}</p>
    </div>
    <div class="memo-section" id="s02">
      <div class="section-heading"><span class="section-num">02</span><span class="section-title">Immediate Priority Action</span></div>
      <div class="action-box">
        <div class="action-label">Single Next Action</div>
        <div class="action-text">${action.action||''}</div>
        ${action.citation ? `<button class="cite-btn" onclick="openDrawer('${esc(action.citation)}','action','${esc(action.action||'')}')">📎 ${action.citation}<span class="cite-arrow">↗</span></button>` : ''}
        <div class="action-rationale">${action.why_this_now||''}</div>
      </div>
    </div>

    <!-- 03 RISK -->
    ${flags.length ? `
    <div class="memo-section" id="s03">
      <div class="section-heading"><span class="section-num">03</span><span class="section-title">Risk Assessment</span></div>
      <table class="risk-table"><tbody>${riskRows}</tbody></table>
    </div>` : ''}

    <!-- 04 EVIDENCE -->
    ${evidence.length ? `
    <div class="memo-section" id="s04">
      <div class="section-heading"><span class="section-num">04</span><span class="section-title">Regulatory Evidence</span></div>
      ${evItems}
    </div>` : ''}

    <!-- 05 DEFERRED -->
    ${deferred.length ? `
    <div class="memo-section" id="s05">
      <div class="section-heading"><span class="section-num">05</span><span class="section-title">Deferred Items — Not Required Now</span></div>
      <ul class="deferred-list">${defItems}</ul>
    </div>` : ''}

    <!-- 06 FOLLOW-UP -->
    ${response.follow_up_question ? `
    <div class="memo-section" id="s06">
      <div class="section-heading"><span class="section-num">06</span><span class="section-title">Follow-Up Question</span></div>
      <div class="followup-box"><p class="followup-q">${response.follow_up_question}</p></div>
    </div>` : ''}

    <!-- FOOTER -->
    <div class="memo-footer">
      <p class="memo-disclaimer">This advisory memorandum is generated by the Stage-Aware Regulatory Advisor. All citations are sourced from EU MDR 2017/745, Swiss MedDO (RS 812.213), and EU AI Act 2024/1689. This document does not constitute legal advice and should be reviewed by a qualified regulatory affairs professional before relying upon it for compliance decisions.</p>
    </div>`;

  document.getElementById('memo-doc').innerHTML = html;
  buildTOC(intake, response, session_id);
  memoPlainText = buildPlainText(intake, response, session_id);
  if(state.email) document.getElementById('email-btn').setAttribute('data-email', state.email);
  document.getElementById('memo-wrap').className = 'visible';
  document.getElementById('memo-wrap').scrollIntoView({behavior:'smooth', block:'start'});
}

  if(intake.deadline_warning) hardFlagsHtml += `<div class="hard-flag"><span class="hard-flag-icon">⚠️</span><span class="hard-flag-text"><strong>DEADLINE — swissdamed:</strong> Mandatory registration by 1 July 2026. Less than 90 days remain.</span></div>`;
  if(intake.ch_rep_required)  hardFlagsHtml += `<div class="hard-flag"><span class="hard-flag-icon">🇨🇭</span><span class="hard-flag-text"><strong>CH REPRESENTATIVE REQUIRED</strong> — Non-Swiss manufacturer targeting CH market must designate a Swiss Authorised Representative (Swiss MedDO Art. 53).</span></div>`;

/* ── TOC Builder ─────────────────────────────────────────────── */
function buildTOC(intake, response, session_id){
  const mktMap = {EU:'European Union',CH:'Switzerland','CH+EU':'EU + Switzerland'};
  const stgMap = {idea:'Idea',prototype:'Prototype',clinical_trial:'Clinical Trial',
    'pre-submission':'Pre-Submission','post-CE':'Post CE Mark','post-swissdamed':'Post swissdamed'};
  const sections = [
    {id:'s01',label:'01 Executive Summary'},
    {id:'s02',label:'02 Priority Action'},
  ];
  if((response.risk_flags||[]).length) sections.push({id:'s03',label:'03 Risk Assessment'});
  if((response.supporting_evidence||[]).length) sections.push({id:'s04',label:'04 Regulatory Evidence'});
  if((response.deferred_items||[]).length) sections.push({id:'s05',label:'05 Deferred Items'});
  if(response.follow_up_question) sections.push({id:'s06',label:'06 Follow-Up Question'});
  const tocLinks = sections.map(s=>`<li class="toc-item"><a href="#${s.id}">${s.label}</a></li>`).join('');
  const mkt = (intake.target_market||[]).map(m=>mktMap[m]||m).join(', ');
  document.getElementById('toc-inner').innerHTML = `
    <div class="toc-label">Contents</div>
    <ul class="toc-list">${tocLinks}</ul>
    <div class="toc-divider"></div>
    <div class="toc-meta-label">Session</div>
    <div class="toc-meta-row"><span>Company</span><span class="toc-meta-val">${intake.company_name||'—'}</span></div>
    <div class="toc-meta-row"><span>Stage</span><span class="toc-meta-val">${stgMap[intake.current_stage]||intake.current_stage}</span></div>
    <div class="toc-meta-row"><span>Market</span><span class="toc-meta-val">${mkt}</span></div>
    <div class="toc-meta-row"><span>AI Device</span><span class="toc-meta-val">${intake.ai_enabled?'Yes':'No'}</span></div>
    <button class="toc-new-btn" onclick="resetUI()">← New Analysis</button>
  `;
}

/* ── Drawer close via overlay/button ───────────────────────────── */
document.addEventListener('click', function(e){
  if(e.target.id==='drawer-overlay' || e.target.id==='drawer-close') closeDrawer();
});

function openDrawer(citation, type, flagText){
  document.getElementById('drawer-citation-lbl').textContent = citation;
  document.getElementById('drawer-heading').textContent =
    type==='risk' ? 'Risk Mitigation Steps' : type==='evidence' ? 'Article Breakdown' : 'How to Execute This Action';
  document.getElementById('drawer-body').innerHTML = `
    <div class="drawer-loading">
      <div class="drawer-spinner"></div>
      <div class="drawer-loading-title">Retrieving ${citation}&hellip;</div>
      <div class="drawer-loading-sub">Searching the regulatory corpus and building your step-by-step plan. This takes about 15 seconds.</div>
    </div>`;
  document.getElementById('drawer').classList.add('open');
  document.getElementById('drawer-overlay').classList.add('open');
  document.body.style.overflow = 'hidden';
  fetch('/expand', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({citation, context_type:type, flag_text:flagText, intake:currentIntake||{}})
  })
  .then(r=>{ if(!r.ok) throw new Error('Server error '+r.status); return r.json(); })
  .then(d=>renderDrawerContent(d, citation))
  .catch(err=>{ document.getElementById('drawer-body').innerHTML=`<div class="drawer-err">⚠️ ${err.message}</div>`; });
}

function closeDrawer(){
  document.getElementById('drawer').classList.remove('open');
  document.getElementById('drawer-overlay').classList.remove('open');
  document.body.style.overflow = '';
}

function renderDrawerContent(data, citation){
  const steps = data.steps || [];
  const summary = data.summary || '';
  const related = data.related_citations || [];
  let html = '';
  if(summary) html += `<div class="drawer-summary">${summary}</div>`;
  html += steps.map((s,i)=>`
    <div class="step-card">
      <div class="step-card-hd" onclick="toggleStep(this)">
        <div class="step-num">${s.step_num||i+1}</div>
        <div class="step-title-text">${s.title||''}</div>
        <span class="step-toggle ${i===0?'open':''}">▾</span>
      </div>
      <div class="step-card-bd ${i===0?'open':''}">
        <div class="step-detail">${s.detail||''}</div>
        ${s.citation?`<div class="step-cite-tag">📎 ${s.citation}</div>`:''}
        ${s.done_when?`<div class="step-done-box"><span class="step-done-lbl">✓ Done when:</span>${s.done_when}</div>`:''}
      </div>
    </div>`).join('');
  if(related.length) html += `<div class="drawer-related"><div class="drawer-rel-label">Related Regulations</div><div class="drawer-rel-tags">${related.map(r=>`<span class="rel-tag">${r}</span>`).join('')}</div></div>`;
  document.getElementById('drawer-body').innerHTML = html || '<div class="drawer-err">No steps returned. Try again.</div>';
}

function toggleStep(hd){
  const bd = hd.nextElementSibling;
  const tog = hd.querySelector('.step-toggle');
  bd.classList.toggle('open');
  tog.classList.toggle('open');
}



function buildPlainText(intake, response, sid){
  const action = response.immediate_next_action || {};
  const flags = response.risk_flags || [];
  let txt = `REGULATORY ADVISORY MEMORANDUM\n`;
  txt += `Prepared for: ${intake.company_name||'Your Company'}\n`;
  txt += `Date: ${formatDate()}   Ref: #${sid}\n`;
  txt += `Stage: ${stageLabel(intake.current_stage)} | Market: ${(intake.target_market||[]).join(', ')}\n\n`;
  txt += `01. EXECUTIVE SUMMARY\n${response.stage_summary||''}\n\n`;
  txt += `02. IMMEDIATE PRIORITY ACTION\n${action.action||''}\nCitation: ${action.citation||''}\n${action.why_this_now||''}\n\n`;
  txt += `03. RISK ASSESSMENT\n`;
  flags.forEach(f=>{ txt += `[${f.severity}] ${f.flag}  → ${f.citation}\n`; });
  txt += `\n04. FOLLOW-UP QUESTION\n${response.follow_up_question||''}\n\n`;
  txt += `---\nThis advisory does not constitute legal advice. Verify with a qualified regulatory professional.`;
  return txt;
}

function sendEmail(){
  const email = state.email || '';
  const subj  = encodeURIComponent(`Regulatory Advisory Memo — ${state.company||'Your Company'} — ${formatDate()}`);
  const body  = encodeURIComponent(memoPlainText.substring(0, 1800));
  window.location.href = `mailto:${email}?subject=${subj}&body=${body}`;
}

function resetUI(){
  currentIntake = null;
  closeDrawer();
  document.getElementById('memo-wrap').className = '';
  document.getElementById('memo-doc').innerHTML = '';
  document.getElementById('memo-session-label').textContent = '';
  document.getElementById('toc-inner').innerHTML = '';
  document.getElementById('loading-wrap').className = 'loading-wrap';
  document.getElementById('intake-wrap').style.display = '';
  document.getElementById('submit-btn').disabled = false;
  goStep(1);
  window.scrollTo({top:0, behavior:'smooth'});
}
</script>

</html>"""


DRILLDOWN_PROMPT = """You are a senior EU MDR / Swiss MedDO regulatory affairs expert.
A MedTech company clicked on a regulatory reference in their advisory memo to get step-by-step guidance.

CITATION CLICKED: {citation}
CONTEXT: {flag_text}
COMPANY: {company_name} | STAGE: {stage} | MARKET: {market}
PRODUCT: {product}

RETRIEVED REGULATORY TEXT:
{chunks_text}

Produce a practical, numbered action plan for THIS specific regulation.
Rules:
- 4 to 7 numbered steps. Each must be something the company can physically do.
- Every step must cite an exact article, annex, or section.
- Tie every step to THIS company's stage and product — no generic advice.
- Each step must have a "done_when" field: a concrete sign the step is complete.
- Summary: 2 sentences max — what this regulation governs and why it matters now.

Produce ONLY raw JSON (no markdown fences) with exactly this structure:
{{
  "summary": "2-sentence plain-language explanation of this regulation and why it matters at this stage",
  "steps": [
    {{
      "step_num": 1,
      "title": "Short action title (max 8 words)",
      "detail": "Detailed explanation of exactly what to do, how, and with whom. Min 2 sentences.",
      "citation": "Exact regulatory reference for this step",
      "done_when": "Observable, concrete sign that this step is complete"
    }}
  ],
  "related_citations": ["other article/annex refs connected to this one"]
}}"""


# ── API ────────────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index():
    return HTML


@app.post("/expand")
async def expand(request: Request):
    """Drill-down endpoint: given a citation + context, retrieve relevant chunks and return step-by-step guidance."""
    body = await request.json()
    citation     = (body.get("citation") or "").strip()
    context_type = body.get("context_type", "action")
    flag_text    = (body.get("flag_text") or "").strip()
    intake       = body.get("intake", {})

    if not citation:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="citation is required")

    loop = asyncio.get_event_loop()

    # Build a targeted query for FAISS retrieval
    query_intake = {
        **intake,
        "blocking_question": f"Explain and give steps for: {citation}. Context: {flag_text[:200]}",
        "product_description": intake.get("product_description", "medical device"),
        "current_stage": intake.get("current_stage", "prototype"),
        "target_market": intake.get("target_market", ["EU"]),
    }

    try:
        from retrieve_context import retrieve
        chunks = await loop.run_in_executor(None, retrieve, query_intake, API_KEY)
    except Exception as e:
        chunks = []

    # Build prompt
    chunks_text = "\n\n".join(
        f"[{c.get('article_or_section','?')}] {c.get('chunk_text','')[:400]}"
        for c in chunks[:5]
    ) if chunks else "No specific regulatory text found in corpus."

    prompt = DRILLDOWN_PROMPT.format(
        citation=citation,
        flag_text=flag_text or "General context",
        company_name=intake.get("company_name", "Company"),
        stage=intake.get("current_stage", "prototype"),
        market=", ".join(intake.get("target_market", ["EU"])),
        product=intake.get("product_description", "medical device")[:200],
        chunks_text=chunks_text,
    )

    try:
        import google.generativeai as genai
        genai.configure(api_key=API_KEY)
        model = genai.GenerativeModel(MODEL)
        response = await loop.run_in_executor(None, lambda: model.generate_content(prompt))
        raw = response.text.strip()
        # Strip markdown fences if present
        if raw.startswith("```"):
            raw = raw.split("```", 2)[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.rsplit("```", 1)[0].strip()
        import json as _json
        result = _json.loads(raw)
    except Exception as e:
        result = {
            "summary": f"Could not retrieve step-by-step guidance for {citation}. Error: {str(e)[:100]}",
            "steps": [],
            "related_citations": []
        }

    return result


@app.post("/analyze")
async def analyze(request: Request):
    body = await request.json()

    # Structured fields from guided form — no LLM parsing needed for these
    company_name  = (body.get("company_name") or "Company").strip()
    market_raw    = body.get("market", "EU")
    stage         = body.get("stage", "prototype")
    device_class  = body.get("device_class", "unknown")
    ai_raw        = body.get("ai_enabled", "unknown")
    problem_text  = (body.get("problem_text") or "").strip()

    # Normalise market list
    if market_raw == "CH+EU":
        target_market = ["CH", "EU"]
    elif market_raw in ("CH", "EU"):
        target_market = [market_raw]
    else:
        target_market = ["EU"]

    # Normalise AI flag
    if ai_raw == "true":
        ai_enabled = True
    elif ai_raw == "false":
        ai_enabled = False
    else:
        ai_enabled = False  # conservative default

    async def stream():
        session_id = str(uuid.uuid4())[:8]
        loop = asyncio.get_event_loop()

        def send(obj):
            return f"data: {json.dumps(obj)}\n\n"

        try:
            # Step 1: build intake directly from structured form (no LLM call)
            yield send({"step": 1})

            today = date.today()
            manufacturer_country = None  # not collected in form; safe default
            ch_rep = any(m == "CH" for m in target_market)  # non-Swiss → always flag if CH
            deadline_warn = (today >= date(2026, 4, 1) and any(m == "CH" for m in target_market))

            # Use LLM only to distil blocking_question from free text
            blocking_q = problem_text[:300] if problem_text else f"What are my immediate regulatory requirements at {stage} stage?"
            if len(problem_text) > 80:
                try:
                    from orchestrator import parse_context_via_llm
                    parsed = await loop.run_in_executor(
                        None, parse_context_via_llm,
                        f"Company: {company_name}. Stage: {stage}. Market: {market_raw}. Problem: {problem_text}",
                        API_KEY, MODEL
                    )
                    bq = parsed.get("blocking_question", "").strip()
                    if bq and len(bq) > 20:
                        blocking_q = bq
                except Exception:
                    pass

            intake = {
                "session_id": session_id,
                "company_name": company_name,
                "product_description": problem_text[:400] or f"{company_name} medical device",
                "current_stage": stage,
                "target_market": target_market,
                "known_device_class": device_class,
                "ai_enabled": ai_enabled,
                "manufacturer_country": manufacturer_country,
                "blocking_question": blocking_q,
                "intake_timestamp": datetime.utcnow().isoformat() + "Z",
                "ch_rep_required": ch_rep,
                "deadline_warning": deadline_warn,
            }

            # Step 2: retrieve
            yield send({"step": 2})
            from retrieve_context import retrieve
            chunks = await loop.run_in_executor(None, retrieve, intake, API_KEY)

            # Step 3: synthesize
            yield send({"step": 3})
            from synthesize_response import synthesize
            response = await loop.run_in_executor(None, synthesize, intake, chunks, API_KEY, MODEL)

            # Persist
            reports_dir = TMP / "reports"
            reports_dir.mkdir(exist_ok=True)
            with open(reports_dir / f"response_{session_id}.json", "w") as f:
                json.dump(response, f, indent=2)

            yield send({"result": {"session_id": session_id, "intake": intake, "response": response}})

        except Exception as e:
            import traceback; traceback.print_exc()
            yield send({"error": str(e)})

    return StreamingResponse(stream(), media_type="text/event-stream")


# ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    if not API_KEY:
        print("❌ LLM_API_KEY not set in .env"); sys.exit(1)
    print("\n" + "=" * 50)
    print("  🏛  REGULATORY ADVISOR — WEB INTERFACE")
    print("  Open: http://localhost:8000")
    print("  Stop: Ctrl+C")
    print("=" * 50 + "\n")
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")
