# 站内开发规划书｜In-site development plan

## 中文（可粘贴）

**项目与赛道：** 媒体交付校验｜智能管理 Skills｜个人参赛。

**对象和问题：** 摄影师、剪辑师与小型制作团队常在 NAS 上维护原始项目与交付副本；只看数量或大小会漏掉遗漏的旁车文件、额外素材和同字节数错拷。

**方案与创新：** 用 Uliya 文件专家仅在两棵明确授权目录中查找、读取属性并计算 SHA-256。按精确相对路径分类缺失、多余、大小不同、摘要不同、已核实、无法核实。输出可复核的双端证据，将覆盖和权限问题与真实差异分开。默认只读；明确请求且有安全目标时，依平台审批另存报告。

**可行性和交付：** 采用官方开发工具、标准 Skill ZIP 和公开文件能力，无第三方服务依赖。提供 Python 标准库参考 CLI、Markdown/JSON 报告、自动测试、使用说明、演示视频与原创声明。初赛前完成静态检查与真实临时目录测试；入围后在分配的 12 月 13–17 日窗口，用授权的真实项目核验触发、差异、权限、可靠性与性能，12 月 18 日截止前提交真机材料。成功标准：差异可追溯，不可读路径不误报，默认不改动素材。

## English

**Project/track:** Media Handoff Preflight, Intelligent Management Skills, solo entrant.

**Audience/problem:** Creators who keep a source project and a delivery copy on their NAS need to detect missing sidecars, extra assets, and same-size wrong copies that counts and sizes alone cannot reveal.

**Approach:** List, stat, and hash files within exactly two authorized trees via the Uliya file expert. Pair by exact relative path and report missing, extra, size mismatch, hash mismatch, verified, or unverified. Surface evidence and incomplete coverage separately. Default to read-only; save a separate report only on explicit request at an authorized destination, under platform approval.

**Delivery and verification:** Official kit, Skill ZIP, documented NAS capabilities, standalone Python stdlib CLI, Markdown/JSON output, tests, README, video and originality statement. Complete static and real-directory checks before preliminaries. If shortlisted, verify triggering, differences, permissions, reliability and performance on authorized real assets during the Dec 13–17 device window; submit device evidence by Dec 18. Success means traceable differences, honest reporting of unreadable scope, and no modifications by default.
