"""命令定义和匹配器"""

from arclet.alconna import config as alc_config
from nonebot_plugin_argot import ArgotExtension
from arclet.alconna import Arparma, ArparmaBehavior
from nonebot_plugin_alconna.builtins.extensions import ReplyRecordExtension
from nonebot_plugin_alconna import (
    At,
    Args,
    Field,
    Option,
    Alconna,
    MultiVar,
    Namespace,
    Subcommand,
    CommandMeta,
    on_alconna,
)

ns = Namespace("skland", disable_builtin_options=set())
alc_config.namespaces["skland"] = ns

CHANNEL_ILLUSTRATIONS_ARGOT = "skland_channel_illustrations"
CHANNEL_AUDIO_ARGOT = "skland_channel_audio"


def _role_option() -> Option:
    return Option(
        "-r|--role",
        Args["role_index", int, Field(completion=lambda: "请输入角色卡片中对应游戏的角色序号")],
        help_text="临时选择自己的游戏角色，不修改默认角色",
    )


class _ChannelAction(ArparmaBehavior):
    def operate(self, interface: Arparma) -> None:
        channel = interface.subcommands.get("channel")
        if not channel or not channel.subcommands:
            return
        if len(channel.subcommands) != 1 or len(interface.subcommands) != 1:
            interface.behave_fail("请一次只执行一项动态频道管理操作")
        if interface.main_args or interface.options or channel.options:
            interface.behave_fail("动态频道管理不支持指定他人或查询选项，仅订阅和授权可在操作后使用 -r 选角")


skland_command = Alconna(
    "skland",
    Args["target?#目标", At | int],
    _role_option(),
    Subcommand(
        "-b|--bind|bind",
        Args["token", str, Field(completion=lambda: "请输入 token 或 cred 绑定森空岛账号")],
        Option("-u|--update|update", help_text="更新由凭证识别的既有森空岛账号"),
        help_text="新增森空岛账号并在角色列表确认后保存",
    ),
    Subcommand("-q|--qrcode|qrcode", help_text="扫码并在角色列表确认后绑定森空岛账号"),
    Subcommand("unbind", help_text="交互选择一个或全部森空岛账号解绑"),
    Subcommand(
        "arksign",
        Subcommand(
            "sign",
            _role_option(),
            Option("--all", help_text="签到所有个人绑定的角色"),
            help_text="个人绑定角色签到",
        ),
        Subcommand(
            "status",
            _role_option(),
            Option("--all", help_text="查看所有绑定角色签到状态(仅超管可用)"),
            help_text="查看绑定角色签到状态",
        ),
        Subcommand("all", help_text="签到所有绑定角色(仅超管可用)"),
        help_text="明日方舟森空岛签到相关功能",
    ),
    Subcommand(
        "efsign",
        Subcommand(
            "sign",
            _role_option(),
            Option("--all", help_text="签到所有个人绑定的角色"),
            help_text="个人绑定角色签到",
        ),
        Subcommand(
            "status",
            _role_option(),
            Option("--all", help_text="查看所有绑定角色签到状态(仅超管可用)"),
            help_text="查看绑定角色签到状态",
        ),
        Subcommand("all", help_text="签到所有绑定角色(仅超管可用)"),
        help_text="终末地森空岛签到相关功能",
    ),
    Subcommand(
        "char",
        Subcommand(
            "set",
            Args[
                "game",
                ["ark", "arknights", "ef", "endfield"],
                Field(completion=lambda: "请输入 ark 或 ef"),
            ],
            Args["index", int, Field(completion=lambda: "请输入角色卡片中的序号")],
            help_text="按游戏切换插件默认角色",
        ),
        Subcommand(
            "-u|--update|update",
            Option("-a|--all|all", help_text="更新全部森空岛账号的角色(仅超管可用)"),
            help_text="同步森空岛账号角色",
        ),
        help_text="查看账号角色、切换默认角色或同步角色",
    ),
    Subcommand(
        "sync",
        Option("-f|--force|force", help_text="强制更新"),
        Option("--img", help_text="更新图片资源(仅超管可用)"),
        Option("--data", help_text="更新数据资源(仅超管可用)"),
        Option("-u|--update|update", help_text="更新时下载并替换已有图片文件"),
        help_text="同步游戏资源",
    ),
    Subcommand(
        "rogue",
        Args["target?#目标", At | int],
        _role_option(),
        Option(
            "-t|--topic|topic",
            Args[
                "topic_name#主题",
                ["傀影", "水月", "萨米", "萨卡兹", "界园", "黑流树海"],
                Field(completion=lambda: "请输入指定topic_id"),
            ],
            help_text="指定主题进行肉鸽战绩查询",
        ),
        help_text="肉鸽战绩查询",
    ),
    Subcommand(
        "rginfo",
        Args["id#战绩ID", int, Field(completion=lambda: "请输入战绩ID进行查询")],
        _role_option(),
        Option("-f|--favored|favored", help_text="是否查询收藏的战绩"),
        help_text="查询单局肉鸽战绩详情",
    ),
    Subcommand(
        "garrison",
        Args["target?#目标", At | int],
        _role_option(),
        Option("-i|--index", Args["record_index", int], help_text="查看所选列表中指定编号的单局详情"),
        Option("-f|--favored", help_text="查询收藏战绩，编号在收藏列表内计算"),
        Option("-a|--all", help_text="显示所选列表的全部战绩，默认只显示首页"),
        help_text="查询卫戍协议生涯、战绩和单局详情",
    ),
    Subcommand(
        "channel",
        Subcommand("sub", _role_option(), help_text="订阅本群动态频道，首次授权可选择自己的方舟角色"),
        Subcommand("unsub", help_text="取消本群动态频道订阅"),
        Subcommand("status", help_text="查看本群动态频道订阅状态"),
        Subcommand("auth", _role_option(), help_text="用自己的方舟角色授权全局动态频道"),
        Subcommand("revoke", help_text="撤销全局动态频道授权"),
        _role_option(),
        Option("-f|--favored", help_text="查看我的赞"),
        Option("-p|--page", Args["page_index", int], help_text="查看所选列表的指定页，首页为 1"),
        Option("-a|--all", help_text="查看所选列表的全部可用动态"),
        Option("-i|--index", Args["post_index", int], help_text="查看所选列表中对应编号的单条动态"),
        help_text="查看本人的罗德岛动态频道",
    ),
    Subcommand(
        "gacha",
        Args["target?#目标", At | int],
        _role_option(),
        Option("-b|--begin|begin", Args["begin", int], help_text="查询起始位置"),
        Option("-l|--limit|limit", Args["limit", int], help_text="查询抽卡记录卡池渲染上限"),
    ),
    Subcommand(
        "import",
        Args["url", str, Field(completion=lambda: "请输入抽卡记录导出链接")],
        _role_option(),
        help_text="导入抽卡记录",
    ),
    Subcommand(
        "efcard",
        Args["target?#目标", At | int],
        _role_option(),
        Option("-a|--all|all", help_text="展示所有角色"),
        Option("-s|--simple|simple", help_text="使用简化背景"),
        help_text="终末地角色面板查询",
    ),
    Subcommand(
        "efwar",
        Args["target?#目标", At | int],
        _role_option(),
        Option("-s|--season|season", Args["season_id", int], help_text="赛季序号，负数从当前赛季回溯"),
        Option("-w|--week|week", Args["week_id", int], help_text="轮换序号"),
        help_text="查询战争回响战绩",
    ),
    Subcommand(
        "efgacha",
        Args["target?#目标", At | int],
        _role_option(),
        Option("-b|--begin|begin", Args["begin", int], help_text="查询起始位置"),
        Option("-l|--limit|limit", Args["limit", int], help_text="查询抽卡记录卡池渲染上限"),
        help_text="获取并展示终末地抽卡记录",
    ),
    Subcommand(
        "box",
        Args["target?#目标", At | int],
        Args["filters", MultiVar(str, "*")],
        _role_option(),
        Option(
            "-o|--ownership|ownership",
            Args["ownership", str],
            help_text="持有状态，默认 owned；可选 owned / unowned / all",
        ),
        Option(
            "-ra|--rarity|rarity",
            Args["rarities", str],
            help_text="稀有度筛选，默认全部；例 6 / 5,6 / 4-6 / all",
        ),
        Option(
            "-p|--profession|profession",
            Args["professions", str],
            help_text="职业筛选，例 近卫 / 先锋,医疗",
        ),
        Option("-b|--branch|branch", Args["branches", str], help_text="职业分支筛选"),
        Option("--position|position", Args["positions", str], help_text="部署位置筛选"),
        Option("--gender|gender", Args["genders", str], help_text="性别筛选"),
        Option("-f|--faction|faction", Args["factions", str], help_text="势力筛选"),
        Option("--race|race", Args["races", str], help_text="种族筛选"),
        Option("--potential|potential", Args["potentials", str], help_text="潜能筛选，例 6 / 5,6 / 3-6"),
        Option(
            "-s|--sort|sort",
            Args["sort", str],
            help_text="排序方式，默认 release；可选 release / acquired / training",
        ),
        Option("-n|--name|name", Args["name", str], help_text="名称模糊筛选"),
        help_text="明日方舟干员查询；可直接追加 6星、近卫、满潜、未拥有、练度等筛选词",
    ),
    namespace=alc_config.namespaces["skland"],
    behaviors=[_ChannelAction()],
    meta=CommandMeta(
        description="通过森空岛查询游戏数据",
        usage="skland --help",
        example="/skland",
    ),
)

skland = on_alconna(
    skland_command,
    aliases={"sk"},
    comp_config={"lite": True},
    skip_for_unmatch=False,
    use_cmd_start=True,
    extensions=[ArgotExtension, ReplyRecordExtension],
)
