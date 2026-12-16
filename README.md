# 圣诞雪屋 · 午夜玩具奇境

《鲸夜平安》25 秒成片保存在本地 `release/WhalePeace/WhalePeace-A-Final-25s.mp4`，由 PICO 模拟器录制，使用模拟客厅和合成手势。背景音乐《星尘奇境》由本地 ACE-Step 生成。

## PICO 应用

在仓库根目录配置 Android SDK 35、JDK 17 和项目所需的 PICO Spatial SDK 依赖。在 Windows PowerShell 中运行以下命令。

```powershell
.\gradlew.bat :app:assembleDebug
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb shell am start -n com.trae.pico.christmas/.platform.LaunchActivity
```

允许手部追踪。面向红色礼盒，等光环亮满，再捏住左右金环向外拉。轻触小屋、横向拂过火车，再轻抚星鲸。三处点亮后，雪橇会洒下 8 颗极光星尘。张开手划过星尘即可送给星鲸。雪橇离场后，轻触星鲸送来的许愿球打开祝福签。喂到至少 5 颗可解锁幻彩回礼，祝福签退场后星鲸会继续巡游。

### PICO 模拟器

在 PICO Emulator 6.3.0 中开启本地 Test Server 和 UI 控制，选择眼手模式（`eye_hand`）。使用 80° 视场和右眼视角。准备 Python 3 和 FFmpeg，并将 `PICO_TEST_CLIENT` 指向模拟器 `client.py` 所在目录。可以在模拟器里操作虚拟手，也可以用脚本录制两种回礼路线：

```powershell
adb -s emulator-5554 shell am force-stop com.trae.pico.christmas
adb -s emulator-5554 shell am start -n com.trae.pico.christmas/.platform.LaunchActivity
python scripts/record-musicbox.py adb emulator-5554 peace-rare rare
```

录制脚本会等场景就绪后模拟双手开盒、点亮三件套和张手挥扫。录制普通暖金回礼时，在重新启动应用后把最后两个参数换成 `peace-gold gold`。录屏和交互日志保存在 `logs/`。ADB 录屏的配乐和音效可按交互日志重新混入：

```powershell
python scripts/mix-musicbox-take.py logs/peace-rare.mp4 logs/peace-rare-mixed.mp4
```

## 网页试玩

在仓库根目录运行 `python -m http.server 8000 --bind 127.0.0.1 --directory web`，打开 [本机试玩页](http://127.0.0.1:8000/forge.html)。也可以用 Python 3 生成单文件离线版。

```powershell
python -X utf8 scripts/bundle-forge.py
```

打开 `release/Guide/Toyverse.html`，点开礼盒，按住星星向上拖动再松开。右上角可静音。网页版使用鼠标或触屏，采用星空背景。PICO 版使用头部朝向和手势追踪。

## 验证范围

PICO 版已在模拟器测试。真机透视、手势精度和性能仍需验证。轨道阴影与车灯是虚拟效果，未实现真实家具的扫描与遮挡。本次改动不涉及 christmas-xr 下的 Unity 工程。
