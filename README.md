# RSI Data Spring Boot · SkillRet 复现

本仓库基于 [rsi-skill-spring-boot](https://github.com/ymxiong/rsi-skill-spring-boot) 的 `ff6db08`，在原有流程引擎上注册 SkillRet 检索节点。Java 按流程 JSON 调用本仓库的 Python 检索服务。浏览器通过 [rsi-data-platform](https://github.com/s1lasqing/rsi-data-platform) 运行整题检索 A 和按需求补查 B。 [原实验报告、问题清单和逐题证据](https://github.com/s1lasqing/skillret-rsi-flow#提交材料)

## 1. 准备工程和工具

在 Windows PowerShell 中，把三个交付仓库克隆到同一目录，保留克隆后的目录名。前端按相对路径 `../rsi-data-visual` 引用画布库。

```powershell
git clone https://github.com/s1lasqing/rsi-data-spring-boot.git
git clone https://github.com/s1lasqing/rsi-data-platform.git
git clone https://github.com/s1lasqing/rsi-data-visual.git
```

已有课程环境可沿用 Java 8、Maven 3.9 和课程 Maven 依赖。还需 Python 3.12、Node.js 24、Yarn 1.22.22、pnpm 11.25.0。检查 `mvn -v` 显示 Java 1.8，`python --version` 显示 3.12。如果系统 Python 不是 3.12，可以通过 `uv venv --seed --python 3.12 .venv` 创建下文的虚拟环境。

如果是空 Maven 缓存，先按课程方式配置有权访问的私服或导入课程提供的缓存。后端会用到 `com.horsecoder:auth:0.1.15` 和 `cc.eamon.open:flow-spring-boot-starter:0.4.14` 等课程依赖。从源码构建流程引擎时，使用 [rsi-flow](https://github.com/ymxiong/rsi-flow) 的 `93cc223`，版本是 `0.4.14`。

有课程私服权限时，可在第 3 步打包命令中去掉 `-o`，并将 `-s` 指向自己机器上的课程 `settings.xml`。离线复跑则使用仓库自带的 `config/maven-offline.xml` 和已有缓存。课程账号配置属于本机文件。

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

### IDEA 调试（与课程视频相同的入口）

1. 在 IDEA 打开仓库根 `pom.xml`，等 Maven 同步完成。Project SDK 和 Maven Runner 都选 Java 8。已有课程依赖缓存时，可以将 Maven 的用户设置文件指向本仓库的 `config/maven-offline.xml`，再开启离线模式。
2. 右上角运行配置选择 **SkillRet AppTestStarter**，点 **Debug**（虫子图标）。它用 `core-test` 的 `AppTestStarter` 启动，默认监听 `33477`。可在 `SkillRetSearchFlow.java` 的 `whole` 方法内打断点。
3. 启动前端的 PowerShell 中设 `$env:SKILLRET_BACKEND_ORIGIN = 'http://127.0.0.1:33477'`，再执行第 4 节。网页点「运行 A/B」后，A、B 各会进入一次 `whole` 的断点。每次按 **F9** 继续，浏览器会显示排名和指标。

该调试配置用 `-Dskillret.local=true` 加载 H2 演示配置。课程原来的 `AppTestStarter` 启动方式仍用原来的开发数据库配置。首次 Maven 同步需能解析 `core-test` 的测试依赖，包括 `com.h2database:h2:1.4.200`。

### 终端打包启动

新开 PowerShell，进入 `rsi-data-spring-boot` 根目录。将当前终端的 `JAVA_HOME` 设为 Java 8 安装目录并检查 `mvn -v`，再用已有课程依赖离线打包。仓库自带的演示配置用 H2 内存库，后端端口为 `33478`。

```powershell
mvn -v
mvn -B -o -s config/maven-offline.xml -pl core-starter -am "-Dmaven.test.skip=true" package
if ($LASTEXITCODE -ne 0) { throw 'Maven 打包失败，请先检查课程依赖。' }

New-Item -ItemType Directory -Force 'local-assets/h2' | Out-Null
Invoke-WebRequest -Uri 'https://repo.maven.apache.org/maven2/com/h2database/h2/1.4.200/h2-1.4.200.jar' -OutFile 'local-assets/h2/h2-1.4.200.jar'
$h2 = (Resolve-Path 'local-assets/h2').Path
$config = ([uri](Resolve-Path 'config/backend.yml').Path).AbsoluteUri
& "$env:JAVA_HOME/bin/java.exe" "-Dloader.path=$h2" `
  -cp 'core-starter/target/core-starter-1.0.0-executable.jar' `
  org.springframework.boot.loader.PropertiesLauncher `
  "--spring.config.additional-location=$config"
```

已有正在工作的课程后端环境，也可以用原来的数据库和启动配置重新编译、启动本仓库，把前端的 `SKILLRET_BACKEND_ORIGIN` 设为实际地址。

默认 H2 演示关闭 Eureka。若要让后端同时在学长已有的 Eureka 中显示 `UP`，保持注册中心运行，在上面 Java 命令后加 `--eureka.client.enabled=true`、`--eureka.client.register-with-eureka=true` 和 `--eureka.client.service-url.defaultZone=http://127.0.0.1:19096/eureka/`，按实际端口改地址。

## 4. 启动画布并验收

新开 PowerShell，进入三个仓库的父目录。先构建画布库，再安装前端依赖。

```powershell
Set-Location 'rsi-data-visual'
yarn install --frozen-lockfile
yarn build:lib

Set-Location '../rsi-data-platform'
pnpm install --frozen-lockfile
pnpm dev --hostname 127.0.0.1 --port 3400
```

打开 [SkillRet 实验页](http://127.0.0.1:3400/skillret-q02592-search)，选 `q-01364`，点 **运行 A/B**。使用原实验索引时，A 命中 **2/3**，B 命中 **3/3**，`specs-dev` 在 B 排第 **5**。也可跑复试题 `q-03910`，核对 **1/2 → 2/2**。题目下拉框共 18 题。 [q-01364 原始结果](https://github.com/s1lasqing/skillret-rsi-flow/blob/a1e29a2c57cb12ceb0ba7b8c5a5b633fd8979240/evidence/q-01364.json)

| 看到什么 | 检查哪里 |
| --- | --- |
| Maven 报 `Cannot resolve` 或 `401` | 课程私服权限、Maven 设置文件以及本机缓存。 |
| 打开页面却没有题目 | Python 是否已监听 `18940`，`/health` 和 `/cases` 是否能返回。 |
| 有题目，运行时连不上 Java | Java 是否启动，前端 `SKILLRET_BACKEND_ORIGIN` 是否对应 Java 实际端口。改了环境变量后需重启前端。 |
| 安装前端时找不到画布库 | 两个前端仓库是否同级，名称是否为 `rsi-data-platform` 和 `rsi-data-visual`，画布是否已构建。 |

如需和原演示并行运行，可以设置 Python 的 `SKILLRET_SEARCH_PORT`，并把 Java、前端的 `SKILLRET_SEARCH_ORIGIN` 指向同一地址。另给 Java 添加 `--server.port` 参数，并让前端的 `SKILLRET_BACKEND_ORIGIN` 指向该端口。各环境变量设在启动对应进程的 PowerShell 窗口中，地址末尾不加斜杠。

## 实验范围

本轮验证三逻辑分片的本地检索；启用 Eureka 时可以看到 Java 后端注册。多实例检索服务发现、跨服务召回与 LLM 自主编排是待验证部分。题目查询写在 `config/retrieval-cases.json` 和 `config/retest-cases.json`，执行连线写在 `flow-skillret-retrieval.json`。 [进阶档复试报告](https://github.com/s1lasqing/skillret-rsi-flow/blob/a1e29a2c57cb12ceb0ba7b8c5a5b633fd8979240/docs/%E8%BF%9B%E9%98%B6%E6%A1%A3-%E5%85%AB%E9%A2%98%E5%A4%8D%E8%AF%95.md)
