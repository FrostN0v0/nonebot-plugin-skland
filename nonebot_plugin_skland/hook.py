from nonebot import logger, get_driver
from nonebot_plugin_alconna import command_manager

from .config import CACHE_DIR, config
from .download import download_img_resource
from .services.resources import update_data_resources
from .integrations.picmenu import register_picmenu_templates
from .exception import RequestException, ResourceUpdateInProgress

driver = get_driver()
shortcut_cache = CACHE_DIR / "shortcut.db"
from .matcher import skland, skland_command


@driver.on_startup
async def startup():
    register_picmenu_templates()
    try:
        await update_data_resources(refresh_metadata=False)
    except ResourceUpdateInProgress:
        logger.info("跳过启动数据资源更新：已有更新正在进行")
    command_manager.load_cache(shortcut_cache, command=skland_command)
    for obsolete_shortcut in ("干员盒", "图鉴", "终末地抽卡更新", "资源更新"):
        skland_command.shortcut(obsolete_shortcut, delete=True)
    logger.debug("Skland shortcuts cache loaded")
    skland.shortcut("森空岛绑定", {"command": "skland bind", "fuzzy": True, "prefix": True})
    skland.shortcut("扫码绑定", {"command": "skland qrcode", "fuzzy": False, "prefix": True})
    skland.shortcut("森空岛解绑", {"command": "skland unbind", "fuzzy": False, "prefix": True})
    skland.shortcut("明日方舟签到", {"command": "skland arksign sign --all", "fuzzy": False, "prefix": True})
    # Preserve all-role signing for the bare shortcut; forward explicit options separately.
    skland.shortcut(
        r"明日方舟签到\s+",
        {"command": "skland arksign sign", "fuzzy": True, "prefix": True, "humanized": "明日方舟签到 <参数>"},
    )
    skland_command.shortcut("签到详情", delete=True)
    skland.shortcut("签到详情", {"command": "skland arksign status", "fuzzy": True, "prefix": True, "compact": False})
    skland.shortcut("全体签到", {"command": "skland arksign all", "fuzzy": False, "prefix": True})
    skland.shortcut("全体签到详情", {"command": "skland arksign status --all", "fuzzy": False, "prefix": True})
    skland.shortcut("树海肉鸽", {"command": "skland rogue --topic 黑流树海", "fuzzy": True, "prefix": True})
    skland.shortcut("界园肉鸽", {"command": "skland rogue --topic 界园", "fuzzy": True, "prefix": True})
    skland.shortcut("萨卡兹肉鸽", {"command": "skland rogue --topic 萨卡兹", "fuzzy": True, "prefix": True})
    skland.shortcut("萨米肉鸽", {"command": "skland rogue --topic 萨米", "fuzzy": True, "prefix": True})
    skland.shortcut("水月肉鸽", {"command": "skland rogue --topic 水月", "fuzzy": True, "prefix": True})
    skland.shortcut("傀影肉鸽", {"command": "skland rogue --topic 傀影", "fuzzy": True, "prefix": True})
    for shortcut in ("卫戍战绩", "卫"):
        skland.shortcut(
            shortcut,
            {"command": "skland garrison", "fuzzy": True, "prefix": True, "compact": False},
        )
    skland.shortcut("动态频道", {"command": "skland channel", "fuzzy": True, "prefix": True, "compact": False})
    for shortcut, action in (("订阅动态频道", "sub"), ("授权动态频道", "auth")):
        skland.shortcut(
            shortcut, {"command": f"skland channel {action}", "fuzzy": True, "prefix": True, "compact": False}
        )
    skland.shortcut("取消订阅动态频道", {"command": "skland channel unsub", "fuzzy": False, "prefix": True})
    skland.shortcut("动态频道订阅状态", {"command": "skland channel status", "fuzzy": False, "prefix": True})
    skland.shortcut("取消动态频道授权", {"command": "skland channel revoke", "fuzzy": False, "prefix": True})
    skland.shortcut("森空岛角色", {"command": "skland char", "fuzzy": False, "prefix": True})
    skland.shortcut(
        "切换方舟角色",
        {"command": "skland char set ark", "fuzzy": True, "prefix": True, "compact": False},
    )
    skland.shortcut(
        "切换终末地角色",
        {"command": "skland char set ef", "fuzzy": True, "prefix": True, "compact": False},
    )
    skland.shortcut("角色更新", {"command": "skland char update", "fuzzy": False, "prefix": True})
    skland.shortcut("全体角色更新", {"command": "skland char update --all", "fuzzy": False, "prefix": True})
    skland.shortcut(
        "资源更新",
        {"command": "skland sync --data", "fuzzy": True, "prefix": True, "compact": False},
    )
    skland.shortcut("战绩详情", {"command": "skland rginfo", "fuzzy": True, "prefix": True})
    skland.shortcut("收藏战绩详情", {"command": "skland rginfo -f", "fuzzy": True, "prefix": True})
    skland.shortcut("方舟抽卡记录", {"command": "skland gacha -l 3", "fuzzy": True, "prefix": True})
    skland.shortcut("导入抽卡记录", {"command": "skland import", "fuzzy": True, "prefix": True})
    skland.shortcut(
        "方舟干员",
        {"command": "skland box", "fuzzy": True, "prefix": True, "compact": False},
    )
    skland.shortcut("终末地签到", {"command": "skland efsign sign --all", "fuzzy": False, "prefix": True})
    skland.shortcut(
        r"终末地签到\s+",
        {"command": "skland efsign sign", "fuzzy": True, "prefix": True, "humanized": "终末地签到 <参数>"},
    )
    skland.shortcut("终末地全体签到", {"command": "skland efsign all", "fuzzy": False, "prefix": True})
    skland_command.shortcut("终末地签到详情", delete=True)
    skland.shortcut(
        "终末地签到详情",
        {"command": "skland efsign status", "fuzzy": True, "prefix": True, "compact": False},
    )
    skland.shortcut("终末地全体签到详情", {"command": "skland efsign status --all", "fuzzy": False, "prefix": True})
    skland.shortcut(r"(ef|zmd)", {"command": "skland efcard", "fuzzy": True, "prefix": True})
    skland.shortcut("终末地抽卡记录", {"command": "skland efgacha", "fuzzy": True, "prefix": True})
    skland.shortcut("战争回响", {"command": "skland efwar", "fuzzy": True, "prefix": True})

    if config.check_res_update:
        try:
            await download_img_resource(force=False, update=False)
        except RequestException as e:
            logger.error(f"资源下载失败: {e}")


@driver.on_shutdown
async def shutdown():
    command_manager.dump_cache(shortcut_cache, command=skland_command)
    logger.debug("Skland shortcuts cache dumped")
