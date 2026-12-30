"""Create a tester-only variant without touching the installed 1FA source."""

import argparse
from pathlib import Path
import re
import shutil


EXPERT = "YG1FA_AuditBounded"
INPUTS = """
input int AuditScore = 0;  // 0 uses the original pair-specific scores
input int AuditStopPips = 35;
input string AuditRunTag = "local";
input double AuditEURUSDWeight = 1.0;
input double AuditAUDUSDWeight = 1.0;
input double AuditUSDCADWeight = 1.0;
input double AuditEURGBPWeight = 1.0;
input double AuditNZDUSDWeight = 1.0;
input int AuditEURUSDScore = 0;
input int AuditAUDUSDScore = 0;
input int AuditUSDCADScore = 0;
input int AuditEURGBPScore = 0;
input int AuditNZDUSDScore = 0;
input bool AuditContinuousMomentum = false;
"""
PAIR_SCORE = """
int AuditScoreForPair(const int idx)
{
   const int overrides[TOTAL_PAIRS] = {AuditEURUSDScore, AuditAUDUSDScore, AuditUSDCADScore,
                                       AuditEURGBPScore, AuditNZDUSDScore};
   if(idx >= 0 && idx < TOTAL_PAIRS && overrides[idx] > 0) return overrides[idx];
   return AuditScore;
}
"""


def change(data, before, after):
    if data.count(before) != 1:
        raise ValueError(f"Expected one occurrence of {before!r}")
    return data.replace(before, after)


def read_source(path):
    raw = path.read_bytes()
    encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    return raw.decode(encoding).replace("\r\n", "\n")


def edit(path, changes):
    data = read_source(path)
    for before, after in changes:
        data = change(data, before, after)
    path.write_text(data, encoding="utf-8")


def mute_diagnostic_prints(path):
    # Match standalone diagnostics while preserving literals, comments and control flow.
    token = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*[\s\S]*?\*/|\bPrint(?:Format)?\s*\(')
    arguments = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*[\s\S]*?\*/|[()]')
    data = read_source(path)
    segments, previous = [], 0
    for match in token.finditer(data):
        if not match.group().startswith("Print") or match.start() < previous:
            continue
        depth = 1
        for arg in arguments.finditer(data, match.end()):
            depth += (arg.group() == "(") - (arg.group() == ")")
            if depth == 0:
                end = re.match(r"\s*;", data[arg.end():])
                if end is None:
                    raise ValueError(f"Unexpected diagnostic in {path.name}")
                segments.extend((data[previous:match.start()], "{}"))
                previous = arg.end() + end.end()
                break
        else:
            raise ValueError(f"Unterminated diagnostic in {path.name}")
    segments.append(data[previous:])
    path.write_text("".join(segments), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("build", type=Path)
    args = parser.parse_args()
    build = args.build
    build.mkdir(parents=True, exist_ok=True)
    for path in args.repo.glob("*.mqh"):
        shutil.copyfile(path, build / path.name)
    shutil.copyfile(Path(__file__).with_name("AuditRisk.mqh"), build / "AuditRisk.mqh")
    expert = build / f"{EXPERT}.mq5"
    shutil.copyfile(args.repo / "Yoogi 1FA.mq5", expert)
    edit(build / "Input.mqh", [("input group \"=== TÙY CHỈNH CHUNG ===\"", INPUTS)])
    edit(build / "Globals.mqh", [
        ("InpMaxDCAPerChain        = 3", "InpMaxDCAPerChain        = 0"),
        ('DXY_SYMBOL = AutoDetectDXY();', 'DXY_SYMBOL = SymbolSelect("DXYm", true) ? "DXYm" : "";'),
        ("double GetPairCTRequiredScore(int idx)\n{", PAIR_SCORE +
         "double GetPairCTRequiredScore(int idx)\n{\n   const int audit_score = AuditScoreForPair(idx);\n   if(audit_score > 0) return audit_score;"),
        ("double GetPairTFRequiredScore(int idx)\n{", "double GetPairTFRequiredScore(int idx)\n{\n   const int audit_score = AuditScoreForPair(idx);\n   if(audit_score > 0) return audit_score;"),
    ])
    edit(build / "Corelogic.mqh", [
        ("double current_debt = GetSystemDebt(idx);\n   bool is_recovery", "double current_debt = 0.0;\n   bool is_recovery"),
        ("double initial_lot = CalculateDCALot(idx, next_dca_seq, lot_calculation_bal);",
         "double initial_lot = 0.0;\n   if(!AuditEntrySize(idx, signal, tick, sl, initial_lot)) return;"),
        ("if(InpAutoSignalTrading && allow_new_entry && G_Pairs[i].enabled)",
         "if(InpAutoSignalTrading && allow_new_entry && G_Pairs[i].enabled && AuditPairWeight(i) > 0 && InpRiskPercent > 0)"),
        ("string sym = G_Pairs[i].symbol;\n\n      // A.",
         "string sym = G_Pairs[i].symbol;\n      if(AuditContinuousMomentum) UpdateIndicatorsState(i);\n\n      // A."),
    ])
    momentum = build / "Indicators.mqh"
    text = read_source(momentum)
    start = text.index("void UpdateIndicatorsState(int idx)")
    end = text.index("\nvoid CheckMomentumStatus", start)
    update = text[start:end]
    update = change(update, "   double cci_val=0, cci_prev=0;",
                    "   static datetime last_cci[TOTAL_PAIRS], last_range[TOTAL_PAIRS];\n"
                    "   datetime closed = AuditContinuousMomentum ? iTime(G_Pairs[idx].symbol, PERIOD_M5, 1) : 0;\n"
                    "   if(AuditContinuousMomentum && (closed <= 0 || (last_cci[idx] == closed && last_range[idx] == closed))) return;\n"
                    "   double cci_val=0, cci_prev=0;")
    update = change(update, "if(ReadCCI_2Bars(G_Pairs[idx].handle_cci, cci_val, cci_prev))\n   {",
                    "if((!AuditContinuousMomentum || last_cci[idx] != closed)\n"
                    "      && ReadCCI_2Bars(G_Pairs[idx].handle_cci, cci_val, cci_prev))\n   {\n       last_cci[idx] = closed;")
    update = change(update, "if(ReadClose_3Bars_Multi(idx, source, source_prev, source_prev2))",
                    "if((!AuditContinuousMomentum || last_range[idx] != closed)\n"
                    "      && ReadClose_3Bars_Multi(idx, source, source_prev, source_prev2))")
    update = change(update, "           double sr = (s1 + s2) / 2.0;",
                    "           last_range[idx] = closed;\n           double sr = (s1 + s2) / 2.0;")
    momentum.write_text(text[:start] + update + text[end:], encoding="utf-8")
    edit(build / "DynamicExitEngine.mqh", [
        ("double debt = GetSystemDebt(idx);", "double debt = 0.0;"),
    ])
    edit(build / "ChainSettlement.mqh", [
        ("CalculateClosedChainRecovery(before, reason, net, credited, position_count, first_seq, last_seq, after);",
         "ZeroMemory(after);"),
    ])
    edit(expert, [
        ('#include "CoreLogic.mqh"', '#include "AuditRisk.mqh"\n#include "Corelogic.mqh"'),
        ("int OnInit()\n{", "int OnInit()\n{\n   if(!MQLInfoInteger(MQL_TESTER)) return INIT_FAILED;\n"
         "   if(InpRiskPercent < 0 || InpRiskPercent > 0.5 || AuditStopPips < 10 || AuditStopPips > 100\n"
         "      || AuditScore < 0 || AuditScore > 100) return INIT_PARAMETERS_INCORRECT;"),
        ("   CreateDisplay();", "   // The display is unnecessary in the audit.\n   // CreateDisplay();"),
        ("   EventSetTimer(3);", "   // The tester audit uses ticks only."),
        ("   InitGlobals();", "   InitGlobals();\n   if(!g_dxy_available) return INIT_FAILED;"),
        ("   ManagePairs();", "   if(AuditCheckDXYHistory()) ManagePairs();"),
    ])
    with expert.open("a", encoding="utf-8") as handle:
        handle.write("\ndouble OnTester() { return AuditSaveHistory(); }\n")
    for path in [expert, *build.glob("*.mqh")]:
        mute_diagnostic_prints(path)
    print(expert)


if __name__ == "__main__":
    main()
