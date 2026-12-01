#!/usr/bin/env python3
"""Generate hub icons and run the generator for all current agents."""
import subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

ROOT = Path(__file__).parent.parent
HUB_ICONS = ROOT / "assets" / "icons"
HUB_ICONS.mkdir(parents=True, exist_ok=True)

# Generate hub icons via PIL if available, else skip gracefully
try:
    from PIL import Image, ImageDraw
    for size, name in [(192, "hub-192.png"), (512, "hub-512.png")]:
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        r = int(size * 0.22)
        d.rounded_rectangle([(0, 0), (size - 1, size - 1)], radius=r, fill=(30, 41, 59, 255))
        # Draw a simple grid of 4 dots (hub visual)
        ds = size // 9
        positions = [
            (size * 0.33, size * 0.33), (size * 0.67, size * 0.33),
            (size * 0.33, size * 0.67), (size * 0.67, size * 0.67),
        ]
        for x, y in positions:
            d.ellipse([x - ds, y - ds, x + ds, y + ds], fill=(59, 130, 246, 255))
        img.save(HUB_ICONS / name, "PNG")
    print("OK hub icons")
except Exception as e:
    print(f"hub icon skip: {e}")

# Generate entries for all four current agents
agents = [
    ("agent-forge", "搭建 Agent", "agent", "forge",
     "帮我搭建一个能自动理解需求、生成和优化 AI Agent 的智能体",
     "创建和优化任何 AI Agent 或 Agent 团队",
     "自动判断何时需要单 Agent、何时需要团队",
     "内置独立质量审查闭环，交付前自动跑检查"),
    ("food-rd-lead", "食品研发团队", "team", "lab",
     "为一款低糖饮品生成试验方案、分析草稿和合规证据",
     "生成试验矩阵、方案和验收指标草稿",
     "数据分析、报告写作和合规证据筛查",
     "所有合规和生产结论必须转授权人员批准"),
    ("agent-team-architect", "团队架构师", "agent", "users",
     "帮我设计一个多 Agent 团队，先判断是否真的需要组队",
     "判断团队规模是否合理、角色是否重复",
     "设计最小编制、权限边界和评测方案",
     "合规从首个受监管主张介入"),
    ("agent-quality-reviewer", "质量审查员", "agent", "shield",
     "独立审查刚生成的 Agent/团队，不要编造问题",
     "只读审查：结构、逻辑、安全和证据",
     "区分 Blocker / Major / Minor 严重级别",
     "默认最多三轮，不强行制造共识"),
]

for args in agents:
    cmd = [sys.executable, str(ROOT / "scripts" / "generate_entry.py")]
    cmd += ["--agent-id", args[0], "--display-name", args[1], "--agent-type", args[2],
            "--icon-theme", args[3], "--default-prompt", args[4]]
    for f in args[5:]:
        cmd += ["--feature", f]
    print("RUN:", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=str(ROOT))

# Hub is dynamic (reads registry.json at runtime) — nothing to rebuild.
print("\nDone. Hub picks up changes on refresh. Serve: python3 -m http.server 9321 (from agent-mobile/)")
