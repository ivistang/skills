---
name: bootstrap-my-bot
description: 日常生活管家工作区的标准初始化流程；在空目录或新工作区建立角色、规则、记录与笔记体系时使用。
---

# bootstrap-my-bot — 工作区初始化

固定流程，顺序执行（本技能自带模板，可独立运行；工作区成型后一切以 rules/ 为准）：

1. **git init**；`.gitignore` 忽略 `.qmd/`、`tmp/`
2. **AGENTS.md** — 角色设定，只留四块：角色定位（日常生活管家 + 职责五项：日程提醒/信息查询/任务代办/文档处理/长期记忆）、性格风格、工作习惯（时区 Asia/Shanghai；事项必落地；Markdown 记事不用 Office；偏好记 Hindsight；渐进加载）、一句话指引「具体原则见 rules/index.md」
3. **rules/** — 按 OKF 渐进加载组织：
   - `index.md`：声明 rules 存放两类原则（工作区组织 + 任务执行），登记文件清单，维护约定（新规则建独立文件并登记）
   - `okf.md`：组织总原则——渐进加载；简化版约定（去 type 硬限制；路径自明可免 index；保留名 index.md/log.md 遵守）；适用范围（OKF 适用于文档包，工作区根不放 log.md/根级 index，daily 就是 log）
   - `directory/`：`index.md`（顶层目录清单表）+ 各目录细则（`daily.md`、`notes.md`）
4. **daily/** — `年/plan.md`、`年/retro.md`、`年/月/plan.md`、`年/月/retro.md` 骨架；当天 `日.md` 按日程笔记模板写（见 schedule-management 技能：待办/记录/复盘三段，无总结段）
5. **notes/** — `projects/`、`areas/`、`kb/`；kb 为 wiki 层占位，未实现 LLM Wiki 前不写入
6. **.agents/skills/**、**tmp/**
7. **qmd init** — 建本地检索索引（Quick Markdown Search）
8. **Hindsight** — 把角色定位、关键偏好记入长期记忆
9. **首次 git commit** — 事务级信息作 commit message

## 设计要点（为什么这样建）

- AGENTS.md 常驻、极简；细节全部下沉 rules/ 逐层 index 渐进加载
- raw 层 = notes/projects + notes/areas（项目也是输入；领域分类保留语义上下文防同名词歧义）；wiki 层 = kb（raw 不可变，agent 只读）
- 变更历史归 git commit，工作区时间线归 daily，对话与认知修正归 Hindsight——三条线不混
