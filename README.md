<!-- markdownlint-disable MD024 MD028 MD033 MD036 MD041 MD046 -->
<div align="center">
  <a href="https://v2.nonebot.dev/store"><img src="https://github.com/FrostN0v0/nonebot-plugin-template/blob/resources/NoneBotPlugin.svg" width="300"  alt="NoneBotPluginLogo"></a>
  <br>
</div>

<div align="center">

# nonebot-plugin-skland

_✨ 通过森空岛查询游戏数据 ✨_

<a href="./LICENSE">
    <img src="https://img.shields.io/github/license/FrostN0v0/nonebot-plugin-skland.svg" alt="license">
</a>
<a href="https://pypi.python.org/pypi/nonebot-plugin-skland">
    <img src="https://img.shields.io/pypi/v/nonebot-plugin-skland.svg" alt="pypi">
</a>
<a href="https://pypi.python.org/pypi/nonebot-plugin-skland">
    <img src="https://img.shields.io/pypi/dm/nonebot-plugin-skland.svg" alt="pypi downloads">
</a>
<img src="https://img.shields.io/badge/python-3.10+-blue.svg" alt="python">
<br>
<a href="https://results.pre-commit.ci/latest/github/FrostN0v0/nonebot-plugin-skland/master">
    <img src="https://results.pre-commit.ci/badge/github/FrostN0v0/nonebot-plugin-skland/master.svg" alt="pre-commit.ci status">
</a>
<a href="https://registry.nonebot.dev/plugin/nonebot-plugin-skland:nonebot_plugin_skland">
  <img src="https://img.shields.io/endpoint?url=https%3A%2F%2Fnbbdg.lgc2333.top%2Fplugin%2Fnonebot-plugin-skland" alt="NoneBot Registry" />
</a>
<a href="https://github.com/astral-sh/uv">
    <img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json" alt="uv">
</a>
<a href="https://github.com/astral-sh/ruff">
<img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/charliermarsh/ruff/main/assets/badge/v2.json" alt="ruff">
</a>
<a href="https://www.codefactor.io/repository/github/FrostN0v0/nonebot-plugin-skland"><img src="https://www.codefactor.io/repository/github/FrostN0v0/nonebot-plugin-skland/badge" alt="CodeFactor" />
</a>

<br />
<a href="#-效果图">
  <strong>📸 演示与预览</strong>
</a>
&nbsp;&nbsp;|&nbsp;&nbsp;
<a href="#-安装">
  <strong>📦️ 下载插件</strong>
</a>
&nbsp;&nbsp;|&nbsp;&nbsp;
<a href="https://qm.qq.com/q/bAXUZu1BdK" target="__blank">
  <strong>💬 加入交流群</strong>
</a>

</div>

## 📖 介绍

通过森空岛查询游戏数据

> [!NOTE]
> 本插件存在大量未经验证的数据结构~~以及 💩 山~~
>
> 如在使用过程中遇到问题，欢迎提 [issue](https://github.com/FrostN0v0/nonebot-plugin-skland/issues/new/choose) 帮助改进项目

<details>
  <summary><kbd>Star History</kbd></summary>
  <picture>
    <img alt="Star History Chart" src="https://api.star-history.com/svg?repos=FrostN0v0/nonebot-plugin-skland&type=Date&theme=dark" />
  </picture>
</details>

## 💿 安装

<details open>
<summary>使用 nb-cli 安装</summary>
在 nonebot2 项目的根目录下打开命令行, 输入以下指令即可安装

    nb plugin install nonebot-plugin-skland

</details>

<details>
<summary>使用包管理器安装</summary>
在 nonebot2 项目的插件目录下, 打开命令行, 根据你使用的包管理器, 输入相应的安装命令

<details>
<summary>pip</summary>

    pip install nonebot-plugin-skland

</details>
<details>
<summary>pdm</summary>

    pdm add nonebot-plugin-skland

</details>
<details>
<summary>uv</summary>

    uv add nonebot-plugin-skland

</details>
<details>
<summary>poetry</summary>

    poetry add nonebot-plugin-skland

</details>
<details>
<summary>conda</summary>

    conda install nonebot-plugin-skland

</details>

打开 nonebot2 项目根目录下的 `pyproject.toml` 文件, 在 `[tool.nonebot]` 部分追加写入

    plugins = ["nonebot_plugin_skland"]

</details>

## ⚙️ 配置

### 配置表

在 nonebot2 项目的`.env`文件中修改配置项

|                配置项                | 必填  |   默认值    |                   说明                    |
| :----------------------------------: | :---: | :---------: | :---------------------------------------: |
|      `skland__github_proxy_url`      |  否   | `"https://gh-proxy.com/"` | GitHub 代理前缀；显式设为空字符串则直连 |
|        `skland__github_token`        |  否   |    `""`     |               GitHub Token                |
|      `skland__check_res_update`      |  否   |   `False`   |         是否在启动时检查图片资源更新          |
|    `skland__auto_update_resources`   |  否   |   `True`    | 每天 09:00 自动更新游戏数据与卡池数据，不下载图片 |
|  `skland__channel_check_interval`    |  否   |    `10`     | 动态频道订阅检查间隔（分钟，正整数） |
| `skland__ark_portrait_cache_enabled` |  否   |   `False`   |      是否按需缓存方舟干员半身图       |
|     `skland__background_source`      |  否   | `"default"` |               背景图片来源                |
| `skland__endfield_background_simple` |  否   |   `False`   |          终末地背景图片简化模式           |
|  `skland__rogue_background_source`   |  否   |  `"rogue"`  |           肉鸽战绩背景图片来源            |
|        `skland__argot_expire`        |  否   |    `300`    |          暗语消息过期时间（秒）           |
|   `skland__ark_card_cache_ttl`    |  否   |    `120`    |       玩家角色卡短期缓存时间（秒）        |
| `skland__ark_card_cache_max_entries` |  否   |    `64`     |       玩家角色卡缓存角色数量上限          |
|      `skland__gacha_render_max`      |  否   |    `30`     | 明日方舟抽卡记录单图渲染上限（单位:卡池） |
|    `skland__ef_gacha_render_max`     |  否   |     `5`     | 终末地每页各类别卡池上限，同时按内容高度分页 |
|     `skland__roster_render_max`     |  否   |    `16`     |      方舟干员单图渲染数量上限       |
|    `skland__forward_image_limit`    |  否   |     `8`     | QQ 每条合并转发的图片数上限（正整数） |
|       `skland__render_timeout`       |  否   |  `180000`   |          模板截图超时时间（毫秒）          |
|   `skland__roster_render_format`   |  否   |  `"jpeg"`  |       方舟干员图片格式：`png` / `jpeg`       |
|    `skland__roster_jpeg_quality`    |  否   |    `90`     |        方舟干员 JPEG 质量（1-100）         |

卫戍战绩、动态频道（含订阅推送）、方舟干员和两款游戏的抽卡记录共用此上限，不改变单张图片的内容。若使用默认值时 NapCat 仍报 `Max payload size exceeded`，可在 `.env` 中将上限调低，例如 `skland__forward_image_limit=4`，重启 Bot 后重试。

> [!TIP]
> 不配置 GitHub 代理时默认使用 [gh-proxy.com](https://gh-proxy.com/)，已有自定义配置不会被覆盖，显式空字符串表示直连。公共代理不保证长期可用；数据更新会在代理请求失败后尝试原站，并保留已有可用数据。GitHub Token 仅发送给官方 API，不发送给代理。

### htmlrender 版本兼容

支持 htmlrender **0.6.5～0.8.x**，旧版用户无需强制升级。

- **0.6.x**：沿用原有配置。
- **0.7.x**：设置 `render_backend=playwright`。
- **0.8.x**：本插件无需额外配置；从旧版升级时，移除或迁移 `render_backend` 等旧配置键，详见 [官方迁移指南](https://github.com/kexue-z/nonebot-plugin-htmlrender/blob/v0.8.1/docs/guides/migration/v0.8.md)。

渲染需要可用的 Playwright 浏览器环境。若 htmlrender 0.8.1 自动安装后仍提示找不到浏览器，请检查浏览器安装及缓存目录配置。

### background_source

`skland__background_source` 控制明日方舟和终末地角色卡片背景，默认为 `default`；`skland__rogue_background_source` 控制肉鸽战绩背景，默认为 `rogue`。

| 配置值 | 角色卡片背景 | 肉鸽战绩背景 |
| --- | --- | --- |
| `default` | 使用内置默认背景 | 使用内置通用背景 |
| `Lolicon` | 联网获取随机背景，按游戏使用 `arknights` 或 `endfield` 标签 | 联网获取带 `arknights` 标签的随机背景 |
| `random` | 从对应游戏的内置背景目录随机选择 | 不支持 |
| `rogue` | 不支持 | 使用当前肉鸽主题的内置背景 |
| `{"uri": "图片地址或路径"}` | 使用自定义背景 | 使用自定义背景 |

方舟干员页面也使用 `skland__background_source`；设为 `default` 时使用纯色背景，其他设置与角色卡片相同。

自定义背景可填写网络图片地址或本地路径，以下以 `skland__background_source` 为例。

<details>
  <summary>自定义背景配置示例</summary>

- 网络链接

  - `uri` 可为网络图片 API，只要返回的是图片即可
  - `uri` 也可以为 base64 编码的图片，如 `data:image/png;base64,xxxxxx` ~~（一般也没人这么干）~~

```env
skland__background_source = '{"uri": "https://example.com/image.jpg"}'
```

- 本地图片

> - `uri` 也可以为本地图片路径，如 `imgs/image.jpg`、`/path/to/image.jpg`
> - 相对路径以 [`nonebot-plugin-localstore`](https://github.com/nonebot/plugin-localstore) 为 Skland 分配的插件数据目录（`get_plugin_data_dir()`）为根目录，不是项目根目录或通用 `data/` 目录。例如插件数据目录为 `data/nonebot_plugin_skland/` 时，`imgs/image.jpg` 对应 `data/nonebot_plugin_skland/imgs/image.jpg`
> - 如果本地图片路径是目录，会随机选择目录下的一张图片作为背景图

```env
skland__background_source = '{"uri": "imgs/image.jpg"}'
```

</details>

## 🎉 使用

> [!NOTE]
> 记得使用[命令前缀](https://nonebot.dev/docs/appendices/config#command-start-%E5%92%8C-command-separator)哦

### 图片帮助（可选）

Bot 同时安装并加载 [nonebot-plugin-picmenu-next](https://github.com/lgc-NB2Dev/nonebot-plugin-picmenu-next) 后，即可使用 Skland 专属图片帮助。支持 PicMenu Next 0.5 系列，不会替换机器人的全局帮助首页；未安装或未加载 PicMenu 时不影响插件的其他功能。

```text
帮助 森空岛
帮助 森空岛 方舟干员
帮助 森空岛 终末地抽卡记录
帮助 -H 森空岛
```

命令需要使用当前 Bot 的命令前缀；图片中的示例会选用配置中的一个可用前缀。总览按账号、明日方舟、终末地和图片交互分组，详情页优先展示常用示例，方舟干员提供筛选速查布局。也可以按当前图片中的功能编号查询详情。

管理功能默认隐藏，`-H` 显示隐藏项；隐藏不是命令权限校验。若希望仅超管能通过普通帮助入口查看隐藏项，在 Bot 配置中设置 `PMN_ONLY_SUPERUSER_SEE_HIDDEN=True`，实际管理命令仍沿用原有超管权限。

若希望 `sk box --help` 等命令也使用图片帮助样式，需由 Bot 管理者开启 `PMN_ALCONNA_GLOBAL_EXT=True`；这类帮助展示命令参数，与 `帮助 森空岛 <功能>` 的中文使用说明不同。未加载 PicMenu 时，仍可使用 `skland --help` 查看文字帮助。

### 🪧 指令总览

权限说明：**所有**表示任何用户均可使用；**超级用户**指 Bot 管理者在 NoneBot `SUPERUSERS` 中配置的用户，群主或群管理员不会自动获得此权限。

<details open>
<summary><b>🔐 账号管理</b></summary>

| 指令                                          | 权限     | 说明                                           |
| --------------------------------------------- | -------- | ---------------------------------------------- |
| `skland bind <token\|cred>`                  | 所有     | 仅私聊，新增森空岛账号并确认角色列表后保存     |
| `skland bind -u <token\|cred>`               | 所有     | 仅私聊，更新由凭证识别的既有森空岛账号         |
| `skland qrcode`                               | 所有     | 扫码后确认角色列表，新增或更新对应账号         |
| `skland unbind`                               | 所有     | 交互选择一个账号或全部账号并二次确认解绑       |
| `skland char`                                 | 所有     | 查看全部森空岛账号、游戏角色及当前插件默认角色 |
| `skland char set <ark\|ef> <序号>`           | 所有     | 按游戏独立序号切换插件默认角色                 |
| `skland char update`                          | 所有     | 逐账号同步自己的森空岛角色                     |
| `skland char update --all`                    | 超级用户 | 逐账号同步所有用户的森空岛角色                 |

群聊中请使用 `skland qrcode` 扫码绑定，不要发送 token 或 cred。

同一 NoneBot 用户可绑定多个森空岛账号。明日方舟与终末地分别维护一个插件默认角色；角色查询、签到、肉鸽、卫戍和抽卡始终使用所选角色所属账号的凭证。角色同步会保留仍有效的默认角色；指向已移除角色的默认设置会清空，需要使用 `skland char set` 重新选择。角色序号不会持久化，同步后请以最新 `skland char` 卡片为准。

**快捷指令：** `森空岛绑定` `扫码绑定` `森空岛解绑` `森空岛角色` `切换方舟角色 <序号>` `切换终末地角色 <序号>` `角色更新` `全体角色更新`

</details>

<details open>
<summary><b>🎮 游戏信息</b></summary>

| 指令            | 权限 | 说明                   |
| --------------- | ---- | ---------------------- |
| `skland`        | 所有 | 查询默认角色信息卡片   |
| `skland --role <序号>` | 所有 | 临时查询自己的指定方舟角色，不切换默认 |
| `skland @某人`  | 所有 | 查询指定用户的角色信息 |
| `skland <QQ号>` | 所有 | 查询指定QQ号的角色信息 |

默认角色由插件按游戏独立管理，不跟随森空岛账号的默认设置。本人尚未选择默认角色时，相关命令会返回最新账号角色卡片并提示使用 `skland char set`。

`--role` 使用最新 `skland char` 卡片中对应游戏的角色序号，不是账号序号或玩家 UID；无需预先设置默认角色，只对本次命令生效。它只允许选择自己的绑定角色，序号无效时会提示重新查看卡片，不会回退到默认角色。裸数字仍表示 QQ 目标，不能用 `skland 2` 代替 `skland --role 2`。

所有按角色执行的入口均支持 `-r` / `--role`：角色卡片、两游戏抽卡查询、战争回响、抽卡导入、方舟干员、肉鸽战绩与详情、卫戍战绩与详情、罗德岛动态频道、两游戏个人签到与签到状态。例：`sk gacha -r 2`、`sk efgacha -r 2`、`sk efwar -r 2`、`sk rogue -r 2`、`sk garrison -r 2`。绑定、解绑、账号管理、资源同步及超管全体签到不按单个游戏角色执行。

干员查询中，`-r` / `--role` 选择角色，`-ra` / `--rarity` 和 `6星` 等自然筛选词筛选星级。例如 `sk box -r 2 -ra 6` 查询第 2 个角色的六星干员。

</details>

<details open>
<summary><b>✍️ 每日签到</b></summary>

#### 明日方舟签到

| 指令                           | 权限     | 说明                      |
| ------------------------------ | -------- | ------------------------- |
| `skland arksign sign --all`    | 所有     | 签到所有绑定角色          |
| `skland arksign sign --role <序号>` | 所有 | 按方舟角色序号签到，不切换默认 |
| `skland arksign status [-r <序号>]` | 所有 | 查询本人全部或指定角色的签到状态 |
| `skland arksign all`           | 超级用户 | 签到所有绑定到 bot 的角色 |
| `skland arksign status --all`  | 超级用户 | 查询所有角色的签到状态    |

**快捷指令：** `明日方舟签到` `签到详情` `全体签到` `全体签到详情`

#### 终末地签到

| 指令                          | 权限     | 说明                      |
| ----------------------------- | -------- | ------------------------- |
| `skland efsign sign --all`    | 所有     | 签到所有绑定角色          |
| `skland efsign sign --role <序号>` | 所有 | 按终末地角色序号签到，不切换默认 |
| `skland efsign status [-r <序号>]` | 所有 | 查询本人全部或指定角色的签到状态 |
| `skland efsign all`           | 超级用户 | 签到所有绑定到 bot 的角色 |
| `skland efsign status --all`  | 超级用户 | 查询所有角色的签到状态    |

**快捷指令：** `终末地签到` `终末地签到详情` `终末地全体签到` `终末地全体签到详情`

两游戏的 `sign` 不带选项时签到默认角色，`-r` / `--role` 与 `--all` 不能同时使用。`-u` 仅用于 `bind` 更新账号、`char` 同步角色和 `sync` 覆盖已有图片；两游戏抽卡命令均直接获取记录，不接受 `-u`。

`明日方舟签到` / `终末地签到` 不带参数时仍签到本人全部角色；追加 `-r 2` 时只签到第 2 个角色。`签到详情 -r 2` / `终末地签到详情 -r 2` 只显示该角色的缓存结果；签到和状态中的 `-r` 都不能与 `--all` 同用。

#### 终末地角色卡片

| 指令                  | 权限 | 说明                         |
| --------------------- | ---- | ---------------------------- |
| `skland efcard`       | 所有 | 查询终末地角色信息卡片，默认展示森空岛展示配置中选择的干员 |
| `skland efcard --role <序号>` | 所有 | 临时查询自己的指定终末地角色，不切换默认 |
| `skland efcard @某人` | 所有 | 查询指定用户的终末地角色信息 |
| `skland efcard -a`    | 所有 | 展示当前角色的全部干员       |
| `skland efcard -s`    | 所有 | 使用简化背景                 |

**快捷指令：** `ef`


#### 战争回响

| 指令 | 权限 | 说明 |
| ---- | ---- | ---- |
| `skland efwar` | 所有 | 查询当前赛季与当前轮换的战争回响战绩 |
| `skland efwar -r <序号>` | 所有 | 临时查询自己的指定终末地角色 |
| `skland efwar -s <赛季> -w <轮换>` | 所有 | 查询指定赛季与轮换；`-s -1` 表示上一赛季 |

**快捷指令：** `战争回响`

</details>

> [!TIP]
> 插件会在每天 00:15 自动为所有明日方舟绑定角色签到，00:20 自动为所有终末地绑定角色签到，一般无需手动签到

<details open>
<summary><b>📦 方舟干员</b></summary>

| 用法 | 说明 |
| --- | --- |
| `方舟干员` | 查询全部星级的已拥有干员，按实装顺序排列 |
| `方舟干员 未拥有 6星` | 查询尚未拥有的六星干员 |
| `方舟干员 全部 5-6星` | 查询五星和六星完整图鉴 |
| `方舟干员 近卫 满潜 练度` | 查询满潜近卫并按练度排列 |
| `方舟干员 @某人 远程 女 最近` | 查询指定用户最近获得的远程女性干员 |
| `方舟干员 -r 2 -ra 6` | 查询自己的第 2 个方舟角色持有的六星干员 |

**可直接使用的自然筛选词：**

| 维度 | 可直接使用的写法 |
| --- | --- |
| 持有状态 | `持有` / `已拥有`；`未拥有` / `未持有` / `缺失` / `缺干员`；`全部` / `图鉴` |
| 星级 | `6星` / `六星` / `6★` / `5-6星` / `四-六星`，支持中文一至六，范围限定为 1–6 星 |
| 职业 | `先锋` / `近卫` / `重装` / `狙击` / `术师` / `医疗` / `辅助` / `特种`，`术士` 等同于 `术师` |
| 职业分支 | 直接使用分支中文名，例如 `铁卫` / `收割者` / `医师` |
| 部署位置 | `近战` / `近战位`；`远程` / `远程位` |
| 性别 | `男` / `男性`；`女` / `女性` / `女士`；`其他` / `未知` |
| 势力与种族 | 直接使用目录中的中文名，例如 `罗德岛` / `炎` / `萨卡兹`；种族还支持 `不明` / `不公开` |
| 潜能 | `满潜`（潜能 6）/ `潜6` / `潜能6` / `6潜` / `潜3-6` / `潜能3-6` / `3-6潜` |
| 排序 | `实装` / `实装顺序`；`获取` / `最近` / `最近获得` / `获取顺序`；`练度` / `练度排序` |
| 名称 | 直接输入干员名称或代号片段，或使用 `名字:阿米娅` / `名称:阿米娅` |

同一维度内为“或”，不同维度之间为“且”；筛选词必须使用空格分隔。查询他人时将 @ 或 QQ 号放在筛选词之前。裸数字会作为 QQ 目标解析，因此星级必须写成 `6星`，潜能必须写成 `潜6` 或 `满潜`。

高级调用支持 `skland box [target] [filters ...] [options]`：`-r` / `--role` 选择自己的角色，`-ra` / `--rarity` 筛选星级；还可使用 `--ownership` 指定持有状态、`--position` 指定部署位置、`--potential` 筛选潜能、`--sort` 选择排序。自然筛选词和高级参数可以混用；集合条件合并为“或”，互相冲突的持有状态、排序或名称会返回明确提示。

页面展示玩家信息和干员卡片，包括精英阶段、等级、潜能、技能与模组。获取排序将最近获得的干员排在前面；练度排序依次比较精英阶段、等级、专精、已解锁模组、技能等级和信赖。未拥有干员没有潜能、获取时间或练度。结果超过 `skland__roster_render_max` 时自动分图，QQ 聊天中使用合并转发，其他平台逐图发送。

</details>

<details open>
<summary><b>🎲 肉鸽战绩</b></summary>

| 指令                          | 权限 | 说明                       |
| ----------------------------- | ---- | -------------------------- |
| `skland rogue [-r <序号>]` | 所有 | 查询默认或指定角色的最新肉鸽战绩 |
| `skland rogue @某人`          | 所有 | 查询指定用户的肉鸽战绩     |
| `skland rogue --topic <主题>` | 所有 | 查询指定主题的肉鸽战绩     |
| `skland rginfo <战绩id> [-r <序号>]` | 所有 | 查询最近战绩的详细信息 |
| `skland rginfo <战绩id> -f [-r <序号>]` | 所有 | 查询收藏战绩的详细信息 |

**主题选项：** `傀影` `水月` `萨米` `萨卡兹` `界园` `黑流树海`

**快捷指令：** `战绩详情` `收藏战绩详情` `傀影肉鸽` `水月肉鸽` `萨米肉鸽` `萨卡兹肉鸽` `界园肉鸽` `树海肉鸽`

</details>

> [!TIP]
> 战绩详情不带 `-r` 时使用回复图片中的数据；带 `-r` 时重新查询自己的指定角色，有回复时沿用该图的肉鸽主题，无回复时使用该角色当前主题。线索、背景等回复交互继续使用原图片携带的数据，不会切回默认角色。

<details open>
<summary><b>卫戍协议</b></summary>

| 指令 | 权限 | 说明 |
| --- | --- | --- |
| `skland garrison` | 所有 | 查询当前卫戍赛季的生涯、常用策略、盟约及战绩首页 |
| `skland garrison -r <序号>` | 所有 | 临时查询自己的指定方舟角色 |
| `skland garrison @某人` | 所有 | 查询指定用户的默认方舟角色 |
| `skland garrison -i <编号>` | 所有 | 查看对应编号的单局阵容、装备与对局详情 |
| `skland garrison -f [-i <编号>]` | 所有 | 查询收藏列表，或该列表中的单局详情 |
| `skland garrison -a` / `skland garrison --all` | 所有 | 显示所选列表的全部可用战绩 |

**快捷指令：** `卫戍战绩`、`卫`，例如 `卫 -a`、`卫 -r 2 -i 1`、`卫 -f -a`

默认查询当前赛季并显示首页。使用 `-a` 查看全部战绩，`-f -a` 查看全部收藏战绩；

</details>

<details open>
<summary><b>罗德岛动态频道</b></summary>

| 指令 | 权限 | 说明 |
| --- | --- | --- |
| `skland channel [-r <序号>]` | 本人 | 以一张长图查看全部动态的首页（每页 8 条） |
| `skland channel -f` | 本人 | 查看「我的赞」 |
| `skland channel -a` | 本人 | 查看所选列表的全部动态，每 8 条一图，QQ 合并转发 |
| `skland channel -p <页码>` | 本人 | 查看当前列表指定页，支持与 `-f` 组合 |
| `skland channel -i <编号>` | 本人 | 按列表图上的编号查看正文和插图 |

**快捷指令：** `动态频道`，例如 `动态频道 -a`、`动态频道 -f -i 2`。

需要通过 token 或扫码绑定自己的方舟角色。`-a`、`-p`、`-i` 三选一；如果编号来自「我的赞」，查看详情时同样加 `-f`。频道只读，不会修改点赞或已读状态。

回复 `-i` 发出的详情图并发送 **`/img`**，Bot 直接发送插图；源图无法发送时使用官方高清图。回复音乐帖的详情图并发送 **`/audio`**，Bot 直接发送音频。

**群订阅**

群主、管理员或 Bot 超级用户在群里发送 `订阅动态频道` 即可。首次订阅时，如果 Bot 尚未获得授权，会询问是否使用发起人已绑定的方舟角色，定期读取「全部动态」并向**所有订阅群**推送新帖。请在 60 秒内回复 `确认` 或 `取消`。已有授权时，其他群可直接订阅，管理员不需要另行绑定。

| 指令 | 权限 | 说明 |
| --- | --- | --- |
| `skland channel sub [-r <序号>]` | 群主、管理员、超级用户 | 订阅当前群，不补发历史动态 |
| `skland channel unsub` | 群主、管理员、超级用户 | 仅取消当前群的订阅 |
| `skland channel status` | 所有群成员 | 查看本群订阅、全局授权和上次检查时间 |
| `skland channel auth [-r <序号>]` | 群主、管理员、超级用户 | 单独授权，不订阅当前群；超级用户也可私聊操作 |
| `skland channel revoke` | 授权者本人、超级用户 | 撤销全局授权，保留各群订阅；可私聊操作 |

授权使用本人通过扫码或 token 绑定的默认方舟角色，也可用 `订阅动态频道 -r 2` 或 `授权动态频道 -r 2` 选角。切换默认角色不影响已有授权，换人授权需先撤销。无需在配置中填写账号凭证，请勿在群里发送 token。

推送不显示个人点赞信息。回复单条动态推送图可使用 `/img`，音乐帖还可使用 `/audio`。手动查询仍使用查询者自己的账号。撤销授权、授权角色被移除或凭证失效后，所有群暂停接收推送，重新授权即可恢复。

</details>

<details open>
<summary><b>🎰 抽卡记录</b></summary>

| 指令                               | 权限 | 说明                   |
| ---------------------------------- | ---- | ---------------------- |
| `skland gacha [-r <序号>]` | 所有 | 查询默认或指定角色的完整抽卡记录 |
| `skland gacha -b <起始id>`         | 所有 | 从指定位置开始查询     |
| `skland gacha -l <结束id>`         | 所有 | 查询到指定位置结束     |
| `skland gacha -b <起始> -l <结束>` | 所有 | 查询指定范围的抽卡记录 |
| `skland import <url> [-r <序号>]` | 所有 | 导入小黑盒记录到默认或指定角色 |

**快捷指令：** `方舟抽卡记录` `导入抽卡记录`

</details>

> [!TIP]
> 抽卡记录使用提示：
>
> - 支持指定范围查询，如 `skland gacha -b -3` 查询倒数 3 个卡池
> - 或者 `skland gacha -b 3 -l 25` 查询第 3 到 25 个卡池
> - 导入记录时，在小黑盒抽卡分析页底部点击`数据管理`导出并复制链接
> - `-r` 可与 `-b` / `-l` 同用；导入仍校验文件中的玩家 UID 与所选角色一致，不会改写默认角色
> - 单页卡池数超过配置的 `skland__gacha_render_max` 会输出多张图片

<details open>
<summary><b>🎰 终末地抽卡记录</b></summary>

| 指令                                 | 权限 | 说明                               |
| ------------------------------------ | ---- | ---------------------------------- |
| `skland efgacha [-r <index>]` | 所有 | 更新并查看默认或指定角色的抽卡记录 |
| `skland efgacha -b <begin> -l <end>` | 所有 | 更新记录，并选择各类别卡池的展示范围 |
| `skland efgacha -l 3` | 所有 | 更新记录并只展示各类别前 3 个卡池 |

**快捷指令：** `终末地抽卡记录`

</details>

> [!TIP]
> 终末地抽卡记录使用提示：
>
> - `-b` / `-l` 设置各类别卡池的起始、结束索引。
> - 记录较多时自动分图，可用 `skland__ef_gacha_render_max` 调整每页各类别的卡池数量。
> - 更新失败时会显示已有的本地记录，并标记“本次未更新”。

升级到支持重构池的版本后，请执行 `nb orm upgrade`，无需清库或重新绑定。

<details open>
<summary><b>🔧 资源管理</b></summary>

| 指令                   | 权限     | 说明                   |
| ---------------------- | -------- | ---------------------- |
| `skland sync`          | 超级用户 | 同时更新图片和数据资源 |
| `skland sync --img`    | 超级用户 | 仅更新图片资源         |
| `skland sync --data`   | 超级用户 | 仅更新数据资源         |
| `skland sync --force`  | 超级用户 | 强制更新，忽略版本检查 |
| `skland sync --update` | 超级用户 | 覆盖已存在的文件       |

**快捷指令：** `资源更新` → `skland sync --data`，仅更新数据；支持追加 `--force` 等参数，参数前需有空格。手动 `skland sync` 仍同时更新图片与数据。

</details>

> [!TIP]
> 资源更新选项说明：
>
> - 可以组合使用选项，如 `skland sync --img --force --update`
> - 图片资源包括干员立绘、技能图标等，数据资源包括卡池数据、角色数据等
> - 图片更新默认跳过已存在的文件，使用 `--update` 可覆盖图片；日常数据更新无需加这个选项。
> - 每天 09:00 自动更新数据，可通过 `skland__auto_update_resources=False` 关闭。
> - 更新失败时保留旧数据；已有更新正在进行时，请稍后重试。

<details>
<summary><b>🎨 暗语功能</b></summary>

暗语功能由 [nonebot-plugin-argot](https://github.com/KomoriDev/nonebot-plugin-argot) 提供支持

**使用方法：** 回复插件渲染的图片消息，发送对应的暗语指令

| 暗语指令     | 对象     | 说明           |
| ------------ | -------- | -------------- |
| `background` | 信息卡片 | 查看卡片背景图 |
| `clue`       | 游戏信息 | 查看角色线索板 |

</details>

### 🎯 快捷指令速查

<details>
<summary>查看所有快捷指令</summary>

| 触发词               | 执行指令                      | 说明               |
| -------------------- | ----------------------------- | ------------------ |
| `森空岛绑定`         | `skland bind`                 | 新增账号并确认角色列表 |
| `扫码绑定`           | `skland qrcode`               | 扫码后确认绑定         |
| `森空岛解绑`         | `skland unbind`               | 交互选择账号解绑       |
| `明日方舟签到`       | `skland arksign sign --all`   | 签到所有角色       |
| `签到详情`           | `skland arksign status`       | 个人签到状态       |
| `全体签到`           | `skland arksign all`          | 全部角色签到       |
| `全体签到详情`       | `skland arksign status --all` | 全部签到状态       |
| `ef`                 | `skland efcard`               | 终末地角色卡片     |
| `终末地签到`         | `skland efsign sign --all`    | 终末地签到         |
| `终末地签到详情`     | `skland efsign status`        | 终末地签到状态     |
| `终末地全体签到`     | `skland efsign all`           | 终末地全部签到     |
| `终末地全体签到详情` | `skland efsign status --all`  | 终末地全部签到状态 |
| `森空岛角色`         | `skland char`                | 查看全部绑定账号和角色 |
| `切换方舟角色 <序号>` | `skland char set ark <序号>` | 切换方舟默认角色       |
| `切换终末地角色 <序号>` | `skland char set ef <序号>` | 切换终末地默认角色     |
| `角色更新`           | `skland char update`          | 逐账号同步角色       |
| `全体角色更新`       | `skland char update --all`    | 逐账号同步所有角色   |
| `资源更新`           | `skland sync --data`          | 更新游戏与卡池数据 |
| `树海肉鸽`           |`skland rogue --topic 黑流树海`| 黑流树海主题战绩   |
| `界园肉鸽`           | `skland rogue --topic 界园`   | 界园主题战绩       |
| `萨卡兹肉鸽`         | `skland rogue --topic 萨卡兹` | 萨卡兹主题战绩     |
| `萨米肉鸽`           | `skland rogue --topic 萨米`   | 萨米主题战绩       |
| `水月肉鸽`           | `skland rogue --topic 水月`   | 水月主题战绩       |
| `傀影肉鸽`           | `skland rogue --topic 傀影`   | 傀影主题战绩       |
| `战绩详情`           | `skland rginfo`               | 查询战绩详情       |
| `收藏战绩详情`       | `skland rginfo -f`            | 查询收藏战绩       |
| `卫戍战绩`、`卫`     | `skland garrison`             | 查询卫戍协议生涯、战绩和单局详情 |
| `动态频道`           | `skland channel`              | 查看本人的罗德岛动态频道 |
| `订阅动态频道`       | `skland channel sub`          | 订阅本群的新动态 |
| `取消订阅动态频道`   | `skland channel unsub`        | 仅退订本群 |
| `动态频道订阅状态`   | `skland channel status`       | 查看订阅和授权状态 |
| `授权动态频道`       | `skland channel auth`         | 用自己的方舟角色为所有订阅群授权 |
| `取消动态频道授权`   | `skland channel revoke`       | 撤销全局授权 |
| `方舟抽卡记录`       | `skland gacha -l 3`           | 查询抽卡记录       |
| `导入抽卡记录`       | `skland import`               | 导入抽卡数据       |
| `终末地抽卡记录`     | `skland efgacha`              | 获取、保存并展示最新记录 |
| `战争回响`           | `skland efwar`                | 查询战争回响赛季与轮换战绩 |
| `方舟干员`           | `skland box`                  | 中文筛选词查询干员 |

角色序号按游戏分别计算，以最新 `森空岛角色` 卡片为准；例如 `切换方舟角色 2` 只切换方舟默认角色，不影响终末地。快捷指令和序号之间保留空格，是否需要 `/` 等命令前缀由 Bot 配置决定。

抽卡、战争回响、导入、干员、肉鸽、卫戍战绩、战绩详情及个人签到/状态的中文快捷指令同样支持追加 `-r <序号>`；例如 `方舟抽卡记录 -r 2`、`终末地抽卡记录 -r 2`、`战争回响 -r 2`、`树海肉鸽 -r 2`、`卫戍战绩 -r 2`。

</details>

### 🪄 自定义快捷指令

基于 [Alconna 快捷指令](https://nonebot.dev/docs/best-practice/alconna/command#command%E7%9A%84%E4%BD%BF%E7%94%A8) 实现

<details>
<summary>点击查看详细说明</summary>

**语法：**

```bash
# 添加快捷指令
/skland --shortcut <自定义指令> <目标指令>

# 删除快捷指令
/skland --shortcut delete <自定义指令>

# 列出所有快捷指令
/skland --shortcut list
```

**示例：**

```bash
# 添加一个签到快捷指令
用户: /skland --shortcut /兔兔签到 "/skland arksign sign --all"
Bot: skland::skland 的快捷指令: "/兔兔签到" 添加成功

# 添加一个查询战绩的快捷指令
用户: /skland --shortcut 查战绩 "skland rogue"
Bot: skland::skland 的快捷指令: "查战绩" 添加成功
```

</details>

> [!NOTE]
>
> - 自定义指令不自动带命令前缀，需要时请手动添加
> - 指令中包含空格时，需要用引号 `""` 包裹

> [!NOTE]
> 推荐使用 `skland qrcode` 扫码绑定，或参考 [token 获取指南](https://docs.qq.com/doc/p/2f705965caafb3ef342d4a979811ff3960bb3c17) 后在私聊使用 token 绑定。保存前均需由命令发起者确认角色列表。
>
> 仅用 cred 新增绑定不会保存 token，无法查询明日方舟抽卡或同步终末地抽卡记录，cred 失效后也无法自动刷新；请使用 token 或扫码更新该账号。
>
> token、cred 和二维码登录结果都是敏感凭证，请勿交给不信任的 Bot 所有者。

### 📸 效果图

<details>
<summary>森空岛图片帮助</summary>

![帮助总览](docs/help_overview.png)

![方舟干员筛选速查](docs/help_roster.png)

![终末地抽卡功能说明](docs/help_detail.png)

</details>

<details id="效果图">
  <summary>🔮 游戏信息</summary>

#### 明日方舟

![方舟卡片](docs/example_1.png)

#### 明日方舟：终末地

![终末地卡片](docs/ef_card.png)

</details>

<details>
  <summary>🗃️ 方舟干员 Box</summary>

![方舟干员box](docs/example_4.png)

</details>

<details>
  <summary>🫖 肉鸽战绩</summary>

![肉鸽战绩](docs/example_2.png)

</details>

<details>
  <summary>🏆 战绩详情</summary>

![战绩详情](docs/example_3.png)

</details>

<details id="游戏信息">
  <summary>🕵️‍♀ 线索板</summary>

![线索板](docs/clue_board.png)

</details>

<details>
  <summary>🦭 抽卡记录</summary>

#### 明日方舟

![明日方舟抽卡记录](docs/gacha_record.png)

#### 终末地

![终末地抽卡记录](docs/ef_gacha.png)

</details>

<details>
  <summary>⚔️ 战争回响</summary>

![战争回响战绩](docs/ef_war_echoes.png)

</details>

## 💖 鸣谢

- [`Alconna`](https://github.com/ArcletProject/Alconna): 简单、灵活、高效的命令参数解析器
- [`NoneBot2`](https://nonebot.dev/): 跨平台 Python 异步机器人框架
- [`yuanyan3060/ArknightsGameResource`](https://github.com/yuanyan3060/ArknightsGameResource): 明日方舟常用素材
- [`KomoriDev/Starify`](https://github.com/KomoriDev/Starify)：超棒的 GitHub Star Trace 工具 🌟📈
- [`KomoriDev/nonebot-plugin-argot`](https://github.com/KomoriDev/nonebot-plugin-argot): 优秀的 NoneBot2 暗语支持

### 贡献者们

<a href="https://github.com/FrostN0v0/nonebot-plugin-skland/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=FrostN0V0/nonebot-plugin-skland&max=100" alt="contributors" />
</a>

## 📢 声明

本插件仅供学习交流使用，数据由 [森空岛](https://skland.com/) 提供，请勿用于商业用途。

使用过程中，任何涉及个人账号隐私信息（如账号 token、cred 等）的数据，请勿提供给不信任的 Bot 所有者（尤其是 token）。

## 📋 TODO

- [x] 完善用户接口返回数据解析
- [x] 使用[`nonebot-plugin-htmlrender`](https://github.com/kexue-z/nonebot-plugin-htmlrender)渲染信息卡片
- [x] 从[`yuanyan3060/ArknightsGameResource`](https://github.com/yuanyan3060/ArknightsGameResource)下载游戏数据、检查数据更新
- [x] 绘制渲染粥游信息卡片
- [x] 支持扫码绑定
- [x] 优化资源获取形式
- [x] 完善肉鸽战绩返回信息解析
- [x] 绘制渲染肉鸽战绩卡片
- [x] 粥游签到自动化
- [x] 实现抽卡记录获取及渲染
- [x] 支持抽卡记录导入(从小黑盒)
- [x] 抽卡记录分页
- [x] 支持终末地角色信息查询及签到
- [x] 支持终末地抽卡记录查询及分页
- [x] 实现 box 查询
- [x] 实现图鉴查询
- [x] 完善多服账号管理
- [ ] ~~扬了不必要的 💩~~
- [ ] 待补充，欢迎 pr
