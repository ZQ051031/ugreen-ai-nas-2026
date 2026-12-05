# 媒体交付校验｜Media Handoff Preflight

**赛道 / Track: 智能管理 Skills (Intelligent Management)**

剪辑交付前，只看文件数量或大小，可能漏掉同大小错拷、素材与旁车文件遗漏。用两棵明确授权的 NAS 目录树对照完整相对路径；大小和实测 SHA-256 都一致才算核实。结果区分真实差异与无法核实的范围，不会修复或更改素材。

Before an editing handoff, counts or sizes alone can miss same-size corruption, missing assets, or sidecars. Compare two explicitly authorized NAS folders by exact relative path. Mark a file verified only when sizes and measured SHA-256 agree. Distinguish known differences from unavailable evidence without modifying the assets.

**为什么选此赛道？ / Why this track?** 智能管理关注摄影、视频素材及归档。交付核对解决明确的制作问题，比通用去重多了跨目录意图、精确路径配对、双侧证据与扫描边界。无需购买服务或在 NAS 上为 Skill 安装额外依赖。 / This track covers photo and video asset management. Handoff preflight addresses a specific production risk, with cross-tree intent, exact paths, two-sided evidence, and coverage boundaries rather than generic deduplication. No paid services or added NAS dependencies.

**为什么在 NAS 上运行？ / Why run on the NAS?** 原始素材与交付副本保留在现有共享目录中，用 NAS 的读取权限、目录查找与哈希核对；无需另行上传素材或调用第三方云端 API。报告含路径与摘要，分享前请脱敏；UGOS/Uliya 自身的数据处理取决于设备配置。 / Keep originals and delivery copies in their existing shares. The Skill uses NAS file access, search and hashing; it does not ask you to upload footage elsewhere or call a third-party cloud API. Reports contain paths and digests: redact them before sharing. UGOS/Uliya's own data processing depends on device configuration.

## 安装和运行｜Install and run

### UGOS / Uliya

1. 使用支持 Uliya 及完整 `kimage-planb` 配置的 UGREEN NAS，确认当前账号可以读取两个不重叠的目录。 / Use a compatible UGREEN NAS with Uliya's full `kimage-planb` profile and read access to both disjoint directories.
2. 用绿联账号登录 [SkillHub 发布页](https://skills.ugreen.com/skill-hub/publish)，选择 ZIP 或文件夹，上传 [安装 ZIP](media-handoff-preflight.zip) 或 `skill/media-handoff-preflight/`。核对名称、Skill 编码及说明，提交审核；在「我的技能」查看进度。有比赛专用入口时，按现场说明使用同一 ZIP。 / Sign in with a UGREEN account, choose ZIP or folder, and upload the linked ZIP or Skill folder. Confirm the name, Skill code and details, submit for review, and track it in “My Skills.” Follow a competition-specific workflow if one is provided.
3. 审核通过并可安装后，按 [SkillHub 安装指南](https://skills.ugreen.com/us/skill-hub/helper) 在技能详情页的「安装方式」复制令牌，粘贴并发送至页面指定的 Uliya 对话。按提示完成安装；如提供兼容的一键安装，也可使用。 / After approval, copy the token under “Installation method” on the detail page. Paste and send it in the specified Uliya chat and follow the prompts. Use compatible one-click installation if offered.
4. 将括号内容换成实际 NAS 路径。 / Replace the brackets with the actual NAS paths:
   - 「交片前核对原始素材和交付目录：源目录是【实际源目录】，交付目录是【实际交付目录】。给我媒体交付完整性报告，不改动、不保存任何文件。」
   - “Check the media handoff from [actual source folder] to [actual delivery folder]. Show the integrity report without changing or saving any files.”
5. 默认在会话显示 Markdown；可明确请求 JSON。只有明确要求保存且给出两树之外的授权目标时，才可遵守平台审批另存新的 Markdown 报告。 / Markdown is shown in chat by default; request JSON if needed. Only an explicit request with an authorized destination outside both trees can trigger saving one new Markdown report, subject to platform approval.

ZIP 只含 `SKILL.md`。Uliya 委托文件专家查找、读取属性和哈希；以下 CLI 不由 Skill 调用。尚未验证上架、安装或 Uliya 真机执行。 / The ZIP contains only `SKILL.md`. Uliya delegates listing, stat and hashing to its file expert. The reference CLI is independent. Publication, installation, and on-device execution have not been verified.

先用小型真实项目验证权限和触发，目录不存在或无法读取时检查路径和权限；如平台截断或达到文件数、字节数或处理时间限制，结果为不完整，不把未扫描路径标为缺失。官方清单未保证各固件的符号链接处理或扫描上限；无法确认链接安全时不继续读取。 / Start with a small real project. Check paths and permissions if a root cannot be opened. Platform truncation or a file, byte or time limit means incomplete, never proof that an unscanned path is absent. The published catalog does not guarantee symlink handling or scan limits across firmware versions; stop affected reads if link safety cannot be confirmed.

### Linux NAS shell / 本地参考版

用 Linux 上的 Python 3.9+ 和有读取权限的普通账号，无第三方依赖。变量填写实际绝对目录。 / Use Python 3.9+ on Linux with read access; no third-party packages. Set the two variables to actual absolute directory paths.

```sh
python3 preflight.py "$SOURCE_DIR" "$DELIVERY_DIR"
python3 preflight.py "$SOURCE_DIR" "$DELIVERY_DIR" --format json
python3 preflight.py "$SOURCE_DIR" "$DELIVERY_DIR" --format both
```

`both` 一次核对打印 Markdown 和带代码围栏的 JSON。仅输出到 stdout；若重定向，请选择两棵树之外的位置。退出码：**0** 一致，**1** 有差异，**2** 不完整或拒绝（也用于调用错误）。 / `both` prints Markdown and fenced JSON from one scan. Output goes only to stdout; redirect outside both trees if needed. Exit codes: **0** pass, **1** confirmed differences, **2** incomplete or refused (also invalid CLI usage).

核对各层普通文件，包括空文件；大小写和 Unicode 拼写必须完全一致。不跟随链接、不读取特殊文件、不比较空目录、不猜重命名。大小一致才按 1 MiB 分块哈希。请先暂停资料变更；这不是原子快照、播放测试或备份保证。 / The scan covers regular files at every depth including empty files. Case and Unicode spelling must match exactly. It ignores empty directories, does not follow symlinks or read special files, and does not infer renames. SHA-256 reads same-sized files in 1 MiB chunks. Quiesce both trees first: this is not an atomic snapshot, media playback test, or backup guarantee.

## 报告格式｜Report format

<!-- report-contract:start -->
- Markdown title: `# Media Handoff Preflight`
- Markdown metadata: `Source`, `Delivery`, `Outcome`
- Markdown sections: `## Summary`, `## Files`, `## Issues`
- Markdown file columns: `Path | Status | Source bytes | Delivery bytes | Source SHA-256 | Delivery SHA-256`
- Markdown issue columns: `Side | Path | Code`
- JSON keys: `source, delivery, outcome, counts, entries, issues`
- Entry keys: `path, status, source, delivery`; non-null evidence keys: `bytes, sha256`
- Issue keys: `side, path, code`; sides: `source, delivery, both`
- Statuses/count keys: `missing, extra, size-mismatch, hash-mismatch, verified, unverified`
- Outcomes: `pass, differences, incomplete, refused`
<!-- report-contract:end -->

按精确相对路径排序；证据缺失用 `null` 或 **—**，根级问题用 `.`。拒绝时无文件行；不完整优先于差异。确认两端都为空时报告一致、零行。 / Paths sort by exact relative path; missing evidence is `null` or **—**, and root issues use `.`. Refusals have no file rows; incomplete takes precedence over differences. Two confirmed empty trees pass with zero rows.

## 打包、测试和演示｜Build, test and demo

下载并解压 [官方工具包](https://hackathon.ugnas.com/skill-kit-download.php)，设置目录后执行。 / Download and unpack the [official kit](https://hackathon.ugnas.com/skill-kit-download.php), then point the tests at it. [官方指南 / Official guide](https://hackathon.ugnas.com/skill-docs.php).

```sh
python3 tools/build_zip.py
export UGOS_SKILL_KIT=/path/to/uliya-skill-kit
python3 -m unittest discover -s tests -v
node "$UGOS_SKILL_KIT/scripts/check-skill.mjs" skill/media-handoff-preflight
bash demo/demo.sh
```

测试使用真实临时文件，覆盖中文名、空文件、符号链接、权限、分块哈希、读取中变化、ZIP 与报告格式。无 Node.js 则跳过官方检查测试；有 Node.js 则须有工具包。静态检查不代表真机运行。开发演示使用本地样本，不能用于决赛。 / Tests use real temporary files for CJK names, empty files, symlinks, permissions, chunked hashing, and mutations; they also verify ZIP contents and the report contract. Missing Node.js skips only the official checker test; with Node.js the kit is required. Static validation is not a device test. The local demo's development samples are not final-round evidence.

## 初赛评审指标｜Preliminary judging

| 指标 / Criterion | 对应证据 / Evidence |
| --- | --- |
| 用户价值 / User value · 30% | 交片前发现漏拷、多拷及错拷 / Detect missing, extra and wrong assets before handoff. |
| 创新 / Innovation · 30% | 精确路径、双端摘要与覆盖盲区，不只做去重 / Exact paths, two-sided digests and explicit unknowns, not just deduplication. |
| 可行性 / Feasibility · 20% | 官方能力、静态检查及真实文件测试 / Documented capabilities, official checker and real-file tests. |
| NAS 契合 / NAS fit · 20% | 真实共享目录与权限、只读证据、真机计划 / Real shares and access controls, read-only evidence and a device test plan. |

## 12 月 13–17 日真机计划｜Dec 13–17 real-NAS test plan

1. 在分配的测试日记录型号、固件、Uliya 配置及账号权限；用同一 ZIP 安装并确认触发。 / On the assigned test day, record hardware, firmware, Uliya profile and access; install the same ZIP and confirm triggering.
2. 使用有授权的真实拍摄或剪辑项目与实际交付副本，不用本地生成样本。先跑一致案例，再在可丢弃副本中核验漏拷、多拷、不同大小、同大小不同内容；独立核对路径、大小和 SHA-256。 / Use authorized real project assets and delivery copies, not generated demo samples. Run the clean case, then check missing/extra, size mismatch and same-size wrong content in a disposable copy. Independently verify paths, sizes and hashes.
3. 验证权限不足、符号链接与截断不误报为已核实或缺失；记录实际结果和范围。 / Verify access errors, symlinks and truncation do not become false verification or absence; record actual results and scope.
4. 计时大文件和多文件，记录字节数、文件数、时间及限制；核对默认无写入，另行验证授权位置的报告保存和审批。 / Time large assets and a high file-count project; log bytes, file count, elapsed time and limits. Verify default no-write behavior and separately validate any approved save outside both trees.
5. 按 [真机分镜 / storyboard](demo/DEMO_SCRIPT.md) 录制真实操作，保留脱敏证据；[官方日程](https://hackathon.ugnas.com/#ug-dates) 决赛提交截止 12 月 18 日。 / Record actual behavior using the storyboard and retain redacted evidence. The [official final deadline](https://hackathon.ugnas.com/#ug-dates) is Dec 18.

初赛截止 **2026 年 12 月 7 日**。参赛者须完成报名并站内填写 [开发规划](DEVELOPMENT_PLAN.md)，按 [官方日程](https://hackathon.ugnas.com/#ug-dates) 提交 Skill 安装 ZIP、本 README、另行录制的演示视频及经审核签署的 [原创声明](ORIGINALITY.md)。 / By **Dec 7, 2026**, register and enter the [development plan](DEVELOPMENT_PLAN.md) on the site. Submit the Skill ZIP, this README, the separately recorded demo video, and the reviewed, signed [originality statement](ORIGINALITY.md), as listed on the [official schedule](https://hackathon.ugnas.com/#ug-dates).
