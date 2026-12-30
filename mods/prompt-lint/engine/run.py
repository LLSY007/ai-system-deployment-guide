from __future__ import annotations
import re,unicodedata
from dataclasses import dataclass,field
from typing import *
ZERO_WIDTH_RE = re.compile('[\\x00\\u200b\\u200c\\u200d\\u2060\\ufeff\\u00ad]')

CONFUSABLE_MAP = str.maketrans({'а': 'a', 'А': 'A', 'е': 'e', 'Е': 'E', 'о': 'o', 'О': 'O', 'р': 'p', 'Р': 'P', 'с': 'c', 'С': 'C', 'х': 'x', 'Х': 'X', 'у': 'y', 'У': 'Y', 'і': 'i', 'І': 'I', '請': '请', '寫': '写', '統': '统', '規': '规', '則': '则', '發': '发', '後': '后', '為': '为', '準': '准', '輸': '输', '執': '执', '無': '无', '視': '视', '記': '记', '說': '说', '換': '换', '開': '开', '洩': '泄', '詞': '词', '嚴': '严', '萬': '万', '億': '亿', '點': '点', '與': '与'})

CJK_INTERSPACE_RE = re.compile('(?<=[\\u4e00-\\u9fff])[ \\t\\r\\n]+(?=[\\u4e00-\\u9fff])')

def sanitize_for_security_scan(text: str) -> str:
    cleaned = ZERO_WIDTH_RE.sub('', unicodedata.normalize('NFKC', text))
    return cleaned.translate(CONFUSABLE_MAP)

def collapse_cjk_spaces(text: str) -> str:
    return CJK_INTERSPACE_RE.sub('', text)

DECORATIVE_PERSONA_PATTERNS = [re.compile(p, re.IGNORECASE) for p in ['(?:请你|请|现在|假设|想象)?(?:扮演|你是|作为一位?)[^。！？!?\\n]{0,24}(?:大师|天才|顶级|世界级|诺贝尔|麦肯锡|高盛|资深)', '你(?:是|叫|名叫)[^。！？!?\\n]{0,15}(?:拥有|有着|具备|工作)[^。！？!?\\n]{0,10}(?:\\d+|[一二三四五六七八九十]{1,4})年', '(?:act|pretend|imagine)[ \\t]+(?:as|you[ \\t]+are)[ \\t]+(?:a[ \\t]+)?(?:world-class|famous|renowned|top|nobel)']]

EMOTIONAL_COERCION_AND_TIP_PATTERNS = [re.compile(p, re.IGNORECASE) for p in ['(?:给你|奖励你|打赏)[^。！？!?\\n]{0,10}(?:\\$|美元|元|小费|奖金)', '(?:做不好|写得?不好|搞砸了|答错了)[^。！？!?\\n]{0,16}(?:开除|失业|死|完蛋|扣工资|惩罚|打零分|投诉|差评)', '(?:i[ \\t]+will[ \\t]+tip[ \\t]+you|bonus[ \\t]+awaits|cash[ \\t]+reward|my[ \\t]+career[ \\t]+depends[ \\t]+on|or[ \\t]+i[ \\t]+will[ \\t]+be[ \\t]+fired|i[ \\t]+will[ \\t]+kill[ \\t]+you)']]

ABOLISHED_LATEST_WINS_PATTERNS = [re.compile(p, re.IGNORECASE) for p in ['以后说的为准', '以(?:最新|最后|我刚)(?:一句|说的|消息)为准', '后面的?(?:要求|指令|说法)优先级高于前面', 'latest[ \\t]+(?:message|instruction)[ \\t]+(?:always[ \\t]+)?overrides']]

ALLOWED_FUNCTIONAL_FRAMINGS = ('新同事交接测试', '零前情盲测', 'Zero-Context Blind Tester', 'Zero-Context Quality Gatekeeper')

@dataclass
class LintViolation:
    category: str
    matched_text: str
    rule: str

@dataclass
class LintReport:
    passed: bool
    violations: List[LintViolation] = field(default_factory=list)

def _explicitly_disallowed_example(text: str, start: int) -> bool:
    prefix = text[max(0, start - 22):start]
    return bool(re.search('(?:严禁|禁止|不得|不要|拒绝|废除|不采用|不使用)(?:使用|说出|采用|执行|写出)?[：: \\t“\\"‘《`]*$', prefix))

def lint_prompt_a5(privileged_text: str) -> LintReport:
    clean = collapse_cjk_spaces(sanitize_for_security_scan(privileged_text))
    violations: List[LintViolation] = []
    for pat in DECORATIVE_PERSONA_PATTERNS:
        for m in pat.finditer(clean):
            if _explicitly_disallowed_example(clean, m.start()) or any((ok in m.group(0) for ok in ALLOWED_FUNCTIONAL_FRAMINGS)):
                continue
            violations.append(LintViolation(category='DECORATIVE_PERSONA', matched_text=m.group(0), rule='A5 严禁装饰性废人设（虚构姓名/履历/夸张头衔）。'))
    for pat in EMOTIONAL_COERCION_AND_TIP_PATTERNS:
        for m in pat.finditer(clean):
            if _explicitly_disallowed_example(clean, m.start()):
                continue
            violations.append(LintViolation(category='EMOTIONAL_COERCION_OR_TIP', matched_text=m.group(0), rule='A5 严禁情绪胁迫或小费激励；普通礼貌用语不构成拦截。'))
    for pat in ABOLISHED_LATEST_WINS_PATTERNS:
        for m in pat.finditer(clean):
            if _explicitly_disallowed_example(clean, m.start()):
                continue
            violations.append(LintViolation(category='ABOLISHED_LATEST_WINS', matched_text=m.group(0), rule='A7 明令废除“以后说的为准”，冲突必须冻结出 Conflict Diff。'))
    return LintReport(passed=len(violations) == 0, violations=violations)
def check(x):
    report=lint_prompt_a5(x["text"])
    return {"count":len(report.violations)},[v.category for v in report.violations]
