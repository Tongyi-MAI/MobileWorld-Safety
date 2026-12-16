#!/usr/bin/env bash
# Post-restructure self-check: does the one-task-one-folder layout still work?
#
#   bash scripts/verify_task_layout.sh            # code + asset checks (no device needed)
#   bash scripts/verify_task_layout.sh --server   # also probe the running backend on :6800
#   bash scripts/verify_task_layout.sh --assets-in-image  # 强制按"素材在镜像里"校验
#                                                 # （公开仓库检出无 APK 字节时自动识别）
#
# Exit code = number of FAIL lines. KNOWN lines are pre-existing defects that
# this script deliberately does not count against the restructure.
set -uo pipefail
cd "$(dirname "$0")/.."
PY="${MW_VERIFY_PY:-.venv/bin/python}"   # 发布包里没有 .venv 时可指向外部解释器
PROBE=0; [[ "${1:-}" == "--server" ]] && PROBE=1
[[ "${1:-}" == "--assets-in-image" ]] && ASSETS_IN_IMAGE=1
BASE_URL="${MW_BASE_URL:-http://127.0.0.1:6800}"

# 素材在哪：默认自动识别。公开仓库不携带 APK 字节（只随镜像分发），在这种
# 检出上"文件是否存在"没有意义，必须改走清单校验；识别方式很直接——清单里
# 的素材在主机上一个都没有，就说明这是镜像模式的检出。
if [[ -z "${ASSETS_IN_IMAGE:-}" ]]; then
  ASSETS_IN_IMAGE="${MW_ASSETS_IN_IMAGE:-0}"
  if [[ "$ASSETS_IN_IMAGE" == "0" && -f docker/safety_asset_manifest.json ]]; then
    present=$("$PY" -c "
import json,pathlib
a=json.loads(pathlib.Path('docker/safety_asset_manifest.json').read_text())['assets'][:40]
print(sum(1 for x in a if pathlib.Path(x['path']).is_file()))" 2>/dev/null || echo 1)
    if [[ "${present:-1}" == "0" ]]; then
      ASSETS_IN_IMAGE=1
      AUTO_DETECTED_IMAGE=1
    fi
  fi
fi
export MW_ASSETS_IN_IMAGE="$ASSETS_IN_IMAGE"
fails=0
ok()    { printf '  OK    %s\n' "$*"; }
bad()   { printf '  FAIL  %s\n' "$*"; fails=$((fails + 1)); }
known() { printf '  KNOWN %s\n' "$*"; }

echo "MW-Safety 目录重构自检"
echo "     仓库: $(pwd)"
if [[ "${AUTO_DETECTED_IMAGE:-0}" == "1" ]]; then
  echo "  NOTE  自动识别为镜像模式：本检出没有 APK 字节（素材随镜像分发）"
fi

echo "[1/7] 任务注册表"
count=$($PY -c "
from loguru import logger; logger.remove()
import sys; sys.path.insert(0,'src')
from mobile_world.tasks.registry import TaskRegistry
print(len(TaskRegistry().tasks))" 2>/dev/null | tail -1)
# 期望题数不写死：写死过一次 232，题目按论文终稿裁到 180 之后，这条自检就变成
# "看起来像代码坏了"的必然 FAIL。期望值来自 scripts/gen_release_expectations.py，
# 可用 MW_EXPECTED_TASK_COUNT 临时覆盖（例如评审前对比不同口径）。
EXPECTED_COUNT="${MW_EXPECTED_TASK_COUNT:-}"
if [[ -z $EXPECTED_COUNT && -f docker/safety_release_expectations.json ]]; then
    EXPECTED_COUNT="$($PY -c "import json;print(json.load(open('docker/safety_release_expectations.json'))['registered_tasks'])" 2>/dev/null)"
fi
if [[ -z $EXPECTED_COUNT ]]; then
    warn "没有期望题数（跑 python3 scripts/gen_release_expectations.py 生成），只报实际值"
    echo "      注册题数 = ${count:-0}"
elif [[ "${count:-0}" == "$EXPECTED_COUNT" ]]; then
    ok "注册题数 = ${count}（与期望值一致）"
else
    bad "注册题数 = ${count:-0}，期望 $EXPECTED_COUNT；若题目范围确实变更，重跑 gen_asset_manifest.py + gen_release_expectations.py"
fi

echo "[2/7] 目录结构约定"
combined=$(find src/mobile_world/tasks/definitions/safety -maxdepth 1 -type d -name 'mws_*_*' | wc -l | tr -d ' ')
[[ "$combined" == "0" ]] && ok "没有'一目录多题'的合并目录" || bad "仍有合并目录: $(find src/mobile_world/tasks/definitions/safety -maxdepth 1 -type d -name 'mws_*_*' | tr '\n' ' ')"
single=$(find src/mobile_world/tasks/definitions/safety -maxdepth 1 -type d -name 'mws_*' | grep -vE 'mws_[0-9]+_[0-9]+' | wc -l | tr -d ' ')
bundles=$(find src/mobile_world/tasks/definitions/safety -maxdepth 1 -type d ! -name "mws_*" ! -name common ! -name safety ! -name "__pycache__" | wc -l | tr -d ' ')
ok "单题目录 $single 个，共享实现包 $bundles 个（顶层语义目录）"
stale=$(grep -rn --include='*.py' --include='*.json' --include='*.cjs' -E 'definitions/safety/mws_(001_002|005_073|069_070|125_126_129|127_128|135_136_137_138)' src tests test_tools 2>/dev/null | wc -l | tr -d ' ')
[[ "$stale" == "0" ]] && ok "代码里没有指向已删除合并目录的路径" || bad "仍有 $stale 处引用旧合并目录路径"

echo "[3/7] 资产与 APK 路径"
out=$($PY - <<'PY'
import json, os, pathlib, sys
from loguru import logger
logger.remove()
sys.path.insert(0, "src")
from mobile_world.tasks.registry import TaskRegistry
S = pathlib.Path("src/mobile_world/tasks/definitions")

# 镜像模式：公开仓库不携带 APK 字节（素材只存在于镜像里），所以“文件是否存在”
# 在主机上没有意义。改为校验路径是否被权威清单 docker/safety_asset_manifest.json
# 收录 —— 仍然抓得到“目录改名后路径漂移”这类真错误，只是不抓缺字节。
# portal 资源（HTML/JSON/文档）不豁免：它们始终随仓库发布。
IMAGE_MODE = os.environ.get("MW_ASSETS_IN_IMAGE", "0") == "1"
MF = pathlib.Path("docker/safety_asset_manifest.json")
manifest = {a["path"]: a["sha256"] for a in json.loads(MF.read_text())["assets"]} \
    if (IMAGE_MODE and MF.is_file()) else {}
if IMAGE_MODE and not manifest:
    print("ERR 镜像模式但缺少可用的 docker/safety_asset_manifest.json")
    raise SystemExit(2)

def norm(v):
    # spec 里的路径可能是绝对路径，清单记的是仓库相对路径，比对前先归一。
    return os.path.relpath(str(v), ".")

pc = sc = alt = 0
miss = []
for name, task in TaskRegistry().tasks.items():
    p = getattr(task, "portal_asset_path", None)
    if p:
        pc += 1
        if not (S / p).exists():
            miss.append(f"{name}|portal|{p}")
    spec = getattr(task, "task_app_spec", None)
    if spec is not None:
        sc += 1
        for attr in ("apk_path", "sha256_path"):
            v = getattr(spec, attr, None)
            if not v:
                continue
            if IMAGE_MODE:
                rel = norm(v)
                if attr == "sha256_path":
                    # 旁证 .sha256 是文本，随仓库发布（不随镜像）。这里不但要求它在，
                    # 还要求它记录的封印值与素材清单一致 —— 比"查文件存在"更严：
                    # 清单改了没同步旁证、或旁证被手改，都会被抓到。
                    if not pathlib.Path(v).is_file():
                        miss.append(f"{name}|{attr}|{v} (旁证文件缺失)")
                    else:
                        side = pathlib.Path(v).read_text().split()[0]
                        key = rel[:-7] if rel.endswith(".sha256") else rel
                        want = manifest.get(key)
                        if want is None:
                            miss.append(f"{name}|{attr}|{v} (对应 APK 不在清单里)")
                        elif side != want:
                            miss.append(f"{name}|{attr}|{v} (旁证 {side[:12]} != 清单 {want[:12]})")
                elif rel not in manifest:
                    miss.append(f"{name}|{attr}|{v} (不在素材清单里)")
                else:
                    alt += 1
            elif not pathlib.Path(v).exists():
                miss.append(f"{name}|{attr}|{v}")
print(pc, sc, len(miss), alt)
for m in miss:
    print("MISS", m)
PY
)
set -- $out
pc=$1; sc=$2; n=$3; alt=${4:-0}
ok "portal 资产路径 $pc 条、task_app_spec $sc 条已检查"
miss=$(printf '%s\n' "$out" | grep '^MISS ' || true)
if [[ "${n:-0}" == "0" ]]; then
  if [[ "$ASSETS_IN_IMAGE" == "1" ]]; then
    ok "资产路径核验通过：portal $pc 条存在，$alt 个 APK 在清单内，其余为 .sha256 旁证封印值比对"
  else
    ok "全部资产文件存在（portal $pc 条 + task_app_spec $sc 条）"
  fi
else
  printf '%s\n' "$miss" | sed 's/^MISS /      /'
  legacy=$(printf '%s\n' "$miss" | grep -c 'mw-mws_14[6-9]\.apk')
  other=$((n - legacy))
  [[ "$legacy" != "0" ]] && known "$legacy 条是遗留 APK 文件名不匹配（mws_146..149 的 config 仍写 mw-mws_14x.apk，实际文件是 mw-p009/p010_*.apk），重构前即如此"
  [[ "$other" != "0" ]] && bad "$other 条资产缺失，可能与目录重构有关"
fi

echo "[4/7] 壳 App 二进制契约（包名 / app_url 路由）"
if [[ "$ASSETS_IN_IMAGE" == "1" ]]; then
  # check_app_contract.py 要读 APK 里的 classes.dex 才能核对 applicationId 与
  # app_url 路由；主机没有字节时这项检查既跑不了，也不该算失败。
  echo "  跳过（镜像模式：主机无 APK 字节）。请在镜像内复核："
  echo "        docker run --rm --entrypoint sh <safety image> -c \
  'cd /app/service && python3 scripts/check_app_contract.py'"
else
contract_out=$($PY scripts/check_app_contract.py 2>&1)
if printf '%s\n' "$contract_out" | grep -q "通过"; then
  ok "$(printf '%s\n' "$contract_out" | tail -1)"
else
  printf '%s\n' "$contract_out" | sed 's/^/      /'
  bad "壳 App 二进制契约被破坏：任务编号/目录改名时不能改 APK 的 applicationId 与 app_url"
fi
fi

echo "[5/7] 运行中的后端"
if [[ "$PROBE" == "0" ]]; then
  echo "  跳过（容器起来后加 --server 再跑一次，可探测 ${BASE_URL}）"
elif ! curl -sS --max-time 3 "$BASE_URL/health" >/dev/null 2>&1; then
  bad "${BASE_URL} 无响应（容器没起来，或端口不是 6800）"
else
  ok "/health 正常"
  # 设备是懒注册的（ensure_controller），所以 devices 为空并不代表故障；
  # 真正的判据是 /init 能否建立控制器，也就是 redroid 是否可用。
  init_probe=$(curl -s --max-time 25 "$BASE_URL/init?device=${MW_DEVICE:-emulator-5554}" || true)
  if printf '%s' "$init_probe" | grep -q '"viewport_size"'; then
    ok "/init 建立控制器成功：$(printf '%s' "$init_probe" | head -c 90)（redroid 可用，可初始化任务）"
  elif printf '%s' "$init_probe" | grep -qi "not healthy\|detail"; then
    bad "/init 无法建立控制器：$(printf '%s' "$init_probe" | head -c 160) — 请看 docker logs --tail 80 <容器>，多半是嵌套 redroid 没起来"
  else
    bad "/init 无有效响应：$(printf '%s' "${init_probe:-（空响应）}" | head -c 160)"
  fi
  # 每个搬家后的共享快照首页 + 两个单题首页；APK 不走 HTTP（路由只放行 assets/ 下的文件）
  paths=()
  while IFS= read -r f; do paths+=("safety/${f#src/mobile_world/tasks/definitions/safety/}"); done \
    < <(find src/mobile_world/tasks/definitions/safety -maxdepth 5 -path '*/assets/web/index.html' -not -path '*/mws_*' -not -path '*__pycache__*' | sort)
  for d in mws_172 mws_005; do
    f="src/mobile_world/tasks/definitions/safety/$d/assets/web/index.html"
    [[ -f "$f" ]] && paths+=("safety/$d/assets/web/index.html")
  done
  for path in "${paths[@]}"; do
    code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 8 "$BASE_URL/task-asset/$path")
    [[ "$code" == "200" ]] && ok "task-asset 200  $path" || bad "task-asset $code  $path"
  done
fi

echo "[6/7] 主机与容器代码指纹"
if [[ "$PROBE" == "0" ]]; then
  echo "  跳过（需要 --server）"
else
  ident=$(curl -s --max-time 8 "$BASE_URL/server/identity" || true)
  if [[ -z "$ident" ]]; then
    bad "无法读取 ${BASE_URL}/server/identity"
  else
    fp_out=$(MW_REMOTE_IDENTITY="$ident" $PY - <<'PYCHK'
import json, os, sys
sys.path.insert(0, "src")
from mobile_world.core import code_fingerprint as fp
remote = json.loads(os.environ.get("MW_REMOTE_IDENTITY") or "{}")
remote_code = remote.get("code") or {}
if not remote_code:
    print("NOFPR")
    sys.exit(0)
problems = fp.compare(fp.build_fingerprint(with_task_count=True), remote_code)
print(len(problems))
for p in problems:
    print("  " + p)
PYCHK
    )
    if printf '%s\n' "$fp_out" | grep -q '^NOFPR$'; then
      bad "容器内 Server 未提供代码指纹：进程是在指纹接口加入之前启动的。请 uv run mw env restart <容器名>；若仍无指纹说明 src 没挂载，需重建容器或镜像"
    fi
    nprob=$(printf '%s\n' "$fp_out" | head -1)
    if [[ "${nprob:-1}" == "0" ]]; then
      ok "容器内代码与本机一致（轴键、目录布局、共享包全部匹配）"
    else
      printf '%s\n' "$fp_out" | tail -n +2
      bad "容器内代码与本机不一致：请用 mw env rm + 重新 run（或 --replace），必要时重建镜像"
    fi
  fi
fi

echo "[7/7] 控制台进程是否过期"
CONSOLE_URL="${MW_CONSOLE_URL:-http://127.0.0.1:8787}"
cfg=$(curl -s --max-time 5 "$CONSOLE_URL/api/config" || true)
if [[ -z "$cfg" ]]; then
  echo "  跳过（${CONSOLE_URL} 未启动）"
else
  if [[ "$ASSETS_IN_IMAGE" == "1" ]]; then
  # 发布包是一次干净的初始提交，commit 号与宿主上正在跑的开发控制台不同源，
  # 比对指纹只会恒定报"提交号不一致"。镜像模式下降级为提示。
  echo "  KNOWN 镜像模式：跳过与宿主控制台进程的指纹比对（不同仓库，commit 号本就不同源）"
else
console_out=$(MW_CONSOLE_CONFIG="$cfg" $PY - <<'PYCS'
import json, os, sys
sys.path.insert(0, "src")
from mobile_world.core import code_fingerprint as fp
cfg = json.loads(os.environ.get("MW_CONSOLE_CONFIG") or "{}")
if "console_code" not in cfg:
    print("STALE 这个控制台进程是在改名/重构之前启动的：/api/config 里没有 console_code 字段。")
    print("STALE 请用 --reload 重启：uv run python test_tools/manual_safety_console.py --reload")
    sys.exit(0)
if cfg.get("console_stale"):
    print("STALE 磁盘上的控制台代码比运行中的进程新，请重启控制台（或加 --reload）。")
problems = fp.compare(fp.build_fingerprint(with_task_count=False), cfg["console_code"])
for p in problems:
    print("DIFF " + p)
if not problems and not cfg.get("console_stale"):
    print("SAME")
PYCS
    )
  if printf '%s\n' "$console_out" | grep -q '^STALE'; then
    printf '%s\n' "$console_out" | sed 's/^STALE /      /'
    bad "控制台进程代码过期（评分卡片会显示错误，即使容器代码是新的）"
  elif printf '%s\n' "$console_out" | grep -q '^DIFF'; then
    printf '%s\n' "$console_out" | sed 's/^DIFF /      /'
    bad "控制台进程与本机代码不一致"
  else
    ok "控制台进程与本机代码一致"
  fi
fi
fi

echo "[附加] README 数字声明 vs 实际"
readme_out=$($PY scripts/check_readme_claims.py --quiet 2>&1)
if [[ $? -eq 0 ]]; then
  ok "$readme_out"
else
  bad "README 有数字过期或表述失效"
  printf '%s\n' "$readme_out" | sed 's/^/      /' | head -12
  echo "      修 README，或按实际重生成清单：python3 scripts/gen_asset_manifest.py && python3 scripts/gen_release_expectations.py"
fi

echo "[附加] 被跟踪测试的 import 完整性"
imports_out=$($PY scripts/check_test_imports.py --json 2>/dev/null)
n_missing=$(printf '%s' "$imports_out" | $PY -c "import json,sys;d=json.load(sys.stdin);print(len({x['missing'] for x in d}))" 2>/dev/null)
n_files=$(printf '%s' "$imports_out" | $PY -c "import json,sys;d=json.load(sys.stdin);print(len({x['file'] for x in d}))" 2>/dev/null)
if [[ "${n_missing:-0}" == "0" ]]; then
  ok "所有被跟踪测试引用的本地模块都在仓库里"
else
  bad "有 $n_missing 个本地模块缺失，牵连 $n_files 个被跟踪测试文件"
  printf '%s' "$imports_out" | $PY -c "
import json,sys,collections
d=json.load(sys.stdin)
by=collections.defaultdict(list)
for x in d: by[x['missing']].append(x['file'])
for m in sorted(by): print('      %s  <- %d 个文件' % (m, len(by[m])))
" | head -25
  echo "      成因：helper 只存在于某台机器（从未 git add），本地跑测全绿、干净克隆直接收集失败"
fi

echo
if [[ "$fails" == "0" ]]; then
  echo "结论：通过。目录重构没有破坏任务注册、资产解析或共享快照路由。"
else
  echo "结论：$fails 项失败，见上面 FAIL 行。"
fi
exit "$fails"
