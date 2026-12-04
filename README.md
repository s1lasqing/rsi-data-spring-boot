# RSI Data Spring Boot · SkillRet 复现

本项目研究**大规模技能库中的检索、触发与拒绝调用**。RSI 页面展示 SkillRet 的整题检索、人工需求补查和 LLM 需求补查。网页提交题号与组别，Java 按流程 JSON 调用 Python 检索服务并返回候选和评测指标。后端基于上游 `rsi-skill-spring-boot` 的 `ff6db08`。[上游后端](https://github.com/ymxiong/rsi-skill-spring-boot) · [阶段任务 4（part2）案例记录](https://github.com/s1lasqing/skillret-rsi-flow)

## 1. 准备工程和工具

在 Windows PowerShell 中，从同一父目录执行以下命令。命令最后的目录名供前端通过 `../rsi-data-visual` 引用画布库。

```powershell
git clone https://github.com/s1lasqing/rsi-data-spring-boot.git rsi-data-spring-boot
git clone https://github.com/s1lasqing/rsi-data-platform.git rsi-data-platform
git clone https://github.com/s1lasqing/rsi-data-visual.git rsi-data-visual
git clone --branch skillret-v0.4.14 https://github.com/s1lasqing/rsi-flow.git rsi-flow
```

运行环境包括 **JDK 8**、Maven 3.9、Python 3.12、Node.js 24、Yarn 1.22.22 和 pnpm 11.25.0。将 `JAVA_HOME` 指向完整 JDK 8，确认 `mvn -v` 显示 Java 1.8，并检查 `$env:JAVA_HOME/lib/tools.jar` 存在，`core-dal` 编译需要这个文件。建议将克隆目录放在 `D:\skillret-lab` 这类英文路径下。`python --version` 应显示 3.12。如果系统 Python 是其他版本，可用 `uv venv --seed --python 3.12 .venv` 创建下文的虚拟环境。

后端需要能解析 `com.horsecoder:auth:0.1.15` 和 `cc.eamon.open:flow-spring-boot-starter:0.4.14` 等 RSI 依赖。如果 Maven 缓存为空，请先配置可访问的 Maven 私服或导入已有依赖缓存。流程引擎源码固定在上游 `93cc223`（`0.4.14`）。当 Maven 已能解析引擎时，`rsi-flow` 源码供浏览。需要装入本地 Maven 缓存时，可在其目录执行 `mvn -B -pl flow-spring-boot-starter -am "-Dmaven.test.skip=true" install`，其余 RSI 私服依赖仍需单独解析。[流程引擎仓库](https://github.com/s1lasqing/rsi-flow)

通过 Maven 私服下载依赖时，在第 3 节的打包命令中去掉 `-o`，并将 `-s` 指向配置私服的本机 `settings.xml`。离线构建可使用仓库自带的 `config/maven-offline.xml` 和已有缓存。

本地演示使用 H2。需要运行 MySQL 环境配置时，在启动 Java 的进程中设置 `RSI_JDBC_URL`、`RSI_JDBC_USERNAME`、`RSI_JDBC_PASSWORD`，按环境需要设置 `RSI_EUREKA_URL`。

## 2. 启动检索服务

新开 PowerShell，进入 `rsi-data-spring-boot` 根目录。首次运行会下载固定版本的 SkillRet 数据和约 1.2 GB 的嵌入模型，然后在 CPU 上生成索引。建好索引后可以重复使用。

```powershell
python -m venv .venv
$python = (Resolve-Path '.venv/Scripts/python.exe').Path
& $python -m pip install -r retrieval/requirements.txt
& $python retrieval/download_assets.py
& $python retrieval/retrieve.py --device cpu --batch-size 8
$env:OMP_NUM_THREADS = '4'
$env:MKL_NUM_THREADS = '4'
& $python -u retrieval/retrieval_demo.py
```

终端出现 `Search ready on localhost:18940` 即可继续。用另一窗口访问 `http://127.0.0.1:18940/health`，应返回 `{"ready":true}`。

产物默认写到 `local-assets/`。已有数据和模型目录时，可在下载、建索引和启动前设置 `$env:SKILLRET_ASSETS`，指向包含 `data/`、`models/` 和 `indexes/` 的目录。已有原实验索引时，把它放在该目录的 `indexes/skillret-full-1024.npz`，可跳过索引构建。原实验索引的 SHA-256 为 `216081a33ac09ba35fa4ddf2f6e8148bde3265d090527f8953eb6af48741e167`。CPU 重建时个别名次可能有数值差异。

## 3. 启动 Java 后端

### IDEA 调试

1. 在 IDEA 打开仓库根 `pom.xml`，等 Maven 同步完成。Project SDK 和 Maven Runner 都选 Java 8。已有完整 Maven 依赖缓存时，可以将 Maven 的用户设置文件指向本仓库的 `config/maven-offline.xml`，再开启离线模式。
2. 右上角运行配置选择 **SkillRet AppTestStarter**，点 **Debug**（虫子图标）。它用 `core-test` 的 `AppTestStarter` 启动，默认监听 `33477`。可在 `SkillRetSearchFlow.java` 的 `whole` 方法内打断点。
3. 启动前端的 PowerShell 中设 `$env:SKILLRET_BACKEND_ORIGIN = 'http://127.0.0.1:33477'`，再执行第 4 节。网页点「运行 A/B」后，A、B 各会进入一次 `whole` 的断点。每次按 **F9** 继续，浏览器会显示排名和指标。

该调试配置用 `-Dskillret.local=true` 启用 H2 内存数据库。直接运行 `AppTestStarter` 时默认使用上游的开发数据库配置。首次 Maven 同步需能解析 `core-test` 的测试依赖，包括 `com.h2database:h2:1.4.200`。

### 终端打包启动

新开 PowerShell，进入 `rsi-data-spring-boot` 根目录。将当前终端的 `JAVA_HOME` 设为 Java 8 安装目录并检查 `mvn -v`，再用本地 Maven 缓存离线打包。仓库自带的本地配置使用 H2 内存数据库，后端端口为 `33478`。

```powershell
mvn -v
mvn -B -o -s config/maven-offline.xml -pl core-starter -am "-Dmaven.test.skip=true" package
if ($LASTEXITCODE -ne 0) { throw 'Maven 打包失败，请检查依赖解析和 Maven 设置。' }

New-Item -ItemType Directory -Force 'local-assets/h2' | Out-Null
Invoke-WebRequest -Uri 'https://repo.maven.apache.org/maven2/com/h2database/h2/1.4.200/h2-1.4.200.jar' -OutFile 'local-assets/h2/h2-1.4.200.jar'
$h2 = (Resolve-Path 'local-assets/h2').Path
$config = ([uri](Resolve-Path 'config/backend.yml').Path).AbsoluteUri
& "$env:JAVA_HOME/bin/java.exe" "-Dloader.path=$h2" `
  -cp 'core-starter/target/core-starter-1.0.0-executable.jar' `
  org.springframework.boot.loader.PropertiesLauncher `
  "--spring.config.additional-location=$config"
```

已有可用的 RSI 后端环境时，也可以沿用其数据库和启动配置，重新编译并启动本仓库，再将前端的 `SKILLRET_BACKEND_ORIGIN` 设为实际地址。

本地 H2 配置默认关闭 Eureka。若要将后端注册到正在运行的 Eureka 实例，在上面的 Java 命令后加 `--eureka.client.enabled=true`、`--eureka.client.register-with-eureka=true` 和 `--eureka.client.service-url.defaultZone=http://127.0.0.1:19096/eureka/`，并填写实际的注册中心地址。

## 4. 启动画布并运行示例

新开 PowerShell，进入四个仓库的父目录。先构建画布库，再安装前端依赖。

```powershell
Set-Location 'rsi-data-visual'
yarn install --frozen-lockfile
yarn build:lib

Set-Location '../rsi-data-platform'
pnpm install --frozen-lockfile
pnpm dev --hostname 127.0.0.1 --port 3400
```

这个安装流程使用 Next.js 开发服务器。前端全项目 `tsc --noEmit` 仍会报告缺失类型及类型错误。

打开 [SkillRet 实验页](http://127.0.0.1:3400/skillret-q02592-search)，选 `q-01364`，点 **运行 A/B**。使用原实验索引时，A 命中 **2/3**，B 命中 **3/3**，`specs-dev` 在 B 排第 **5**。也可跑复试题 `q-03910`，核对 **1/2 → 2/2**。题目下拉框共 18 题。 [q-01364 原始结果](https://github.com/s1lasqing/skillret-rsi-flow/blob/a1e29a2c57cb12ceb0ba7b8c5a5b633fd8979240/evidence/q-01364.json)

| 看到什么 | 检查哪里 |
| --- | --- |
| Maven 报 `Cannot resolve` 或 `401` | Maven 私服权限、设置文件以及本机依赖缓存。 |
| 打开页面却没有题目 | Python 是否已监听 `18940`，`/health` 和 `/cases` 是否能返回。 |
| 有题目，运行时连不上 Java | Java 是否启动，前端 `SKILLRET_BACKEND_ORIGIN` 是否对应 Java 实际端口。改了环境变量后需重启前端。 |
| 安装前端时找不到画布库 | 两个前端仓库是否同级，名称是否为 `rsi-data-platform` 和 `rsi-data-visual`，画布是否已构建。 |

如需和原演示并行运行，可以设置 Python 的 `SKILLRET_SEARCH_PORT`，并把 Java、前端的 `SKILLRET_SEARCH_ORIGIN` 指向同一地址。另给 Java 添加 `--server.port` 参数，并让前端的 `SKILLRET_BACKEND_ORIGIN` 指向该端口。各环境变量设在启动对应进程的 PowerShell 窗口中，地址末尾不加斜杠。

## LLM 需求拆分

在启动 Python 检索服务的 PowerShell 进程中配置 `SKILLRET_LLM_API_KEY`，再执行 `./retrieval/start-local-search.ps1`。本机脚本也可读取同一 Windows 用户加密的 `local-assets/llm-credential.dpapi`。模型默认为中转站的 `deepseek-flash`，可通过 `SKILLRET_LLM_MODEL` 和 `SKILLRET_LLM_BASE_URL` 覆盖。拆分规则在 [skillret-llm-split.txt](config/skillret-llm-split.txt)。

在实验页选 `q-02592`，点 **运行 LLM**，查看完整题干、模型从题面生成的补查和最终排名。模型失败时画布仍显示整题结果，页面会标出回退原因。

## 实验过程与结果

**阶段任务 4（part2）验证平台链路。** 用 IDEA 启动 `AppTestStarter`，分别在浏览器运行 A（整题检索）和 B（人工配置需求补查）。Java 流程编排整题检索、补查与结果评测，Python 对三个逻辑分片融合排序。复跑覆盖原十题与八道复试题，18 道中有 8 道召回率提高，5 道经补查找齐全部标注技能。画布可拖动，执行顺序由后端流程 JSON 的 `routes` 定义。页面案例来自 [原十题配置](config/retrieval-cases.json)和[八题复试配置](config/retest-cases.json)。[阶段证据及案例](https://github.com/s1lasqing/skillret-rsi-flow)

**LLM 补查和触发实验使用 SkillRet 全量数据。** 先用完整题干生成可独立检索的需求，每条保留必要输入、输出和硬约束，再分别检索并合并结果。数据包括 4,392 道题、6,006 个技能和 7,187 条标注。后续在官方 `SKILLRET-Embedding-0.6B` 上复用拆分，比较整题、普通补查和带合并检查的补查。固定官方权重与编码配置，严格余弦实验的找齐率见下表。网页的原 RSI 索引采用 1,024 token 上限，官方离线实验采用 32,768 token 上限，结果按各自设置解释。

| 官方检索器，全量 4,392 题 | 找齐题数 | Completeness@10 | Recall@10 |
| --- | ---: | ---: | ---: |
| 整题 O | 3,459 | 78.76% | 87.63% |
| O＋普通 LLM 补查 | 3,502 | 79.74% | 87.78% |
| O＋拆分及合并检查 | 3,497 | 79.62% | 87.61% |

**同预算触发对照。** 在五折折外回放中，每组仅对 25% 的题（1,098 道）触发补查。按题长选题加替换检查找齐 3,498 道，旧标签模型加同一替换检查找齐 3,502 道，新标签模型找齐 3,507 道。旧标签模型对题长的配对差值为 +0.09 个百分点，95% 区间为 −0.16 至 +0.34。替换检查在同一批模型触发题上净多找齐 17 道。旧标签模型加替换检查的单技能召回变化约 +0.05 个百分点，95% 区间下界为 0.00。两档预算的完整结果以及 token 用量见实验报告。

- [官方检索器复现及补查结果](docs/experiments/official-retrieval.txt)
- [按需求补查与候选替换](docs/experiments/selective-supplement.txt)
- [按题触发 LLM 补查](docs/experiments/question-gate.txt)
- [全量同预算触发与替换检查](docs/experiments/question-gate-replacement.txt)

`docs/experiments/` 同时提供同名 JSON 指标汇总。报告中引用的 `local-assets/` 路径对应原实验工作目录里的缓存、逐题排名和离线复算脚本。上文第 2～4 节用于启动交互式 RSI 实验。

当前全量指标评估技能检索和是否触发补查。SkillRet 题均有标注技能，技能拒绝调用需要另外构建带拒绝标签的测试集。阶段任务 4 记录验证了本机 IDEA 和浏览器链路。本次从 GitHub 干净克隆后，使用 JDK 8 和已有 Maven 缓存成功打包，并经 Next.js 开发代理读取 18 道题和执行 A/B。首次跨设备安装仍需验证私服依赖是否可下载。
