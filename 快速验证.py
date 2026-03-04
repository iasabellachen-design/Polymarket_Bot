#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""快速验证配置是否正确"""

import sys

# 检查 web3 是否安装
try:
    from web3 import Web3
    WEB3_AVAILABLE = True
    print("✅ web3 已安装")
except ImportError:
    WEB3_AVAILABLE = False
    print("❌ web3 未安装！请运行: pip install web3")
    print("   或: python -m pip install web3")

# 检查合约地址配置
BULLS_VS_RAPTORS_YES_CTF = "0x32356B2c070c5A12117507B9e048184988701967"

if BULLS_VS_RAPTORS_YES_CTF == "0x0000000000000000000000000000000000000000":
    print("❌ BULLS_VS_RAPTORS_YES_CTF 未配置！")
else:
    print(f"✅ 合约地址已配置: {BULLS_VS_RAPTORS_YES_CTF}")

# 检查监控启用状态
SHADOW_MONITOR_ENABLED = WEB3_AVAILABLE and BULLS_VS_RAPTORS_YES_CTF != "0x0000000000000000000000000000000000000000"

if SHADOW_MONITOR_ENABLED:
    print("✅ 影子监控器已启用，可以正常启动！")
    print("\n点火命令：")
    print("  python ccc.py")
else:
    print("❌ 影子监控器未启用！")
    if not WEB3_AVAILABLE:
        print("   原因：web3 未安装")
    if BULLS_VS_RAPTORS_YES_CTF == "0x0000000000000000000000000000000000000000":
        print("   原因：合约地址未配置")
