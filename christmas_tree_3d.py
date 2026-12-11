#!/usr/bin/env python3
"""
Aurora Noël · 3D 粒子圣诞树（打开即用 · 自动摄像头手势控制 + 照片上传）
=======================================================================
特性：
  1. 打开页面即自动请求摄像头并开启手势控制，无需手动点击开启按钮；
  2. 双引擎识别：优先多镜像加载 MediaPipe 21 点骨骼识别（张开散开 / 握拳聚合 / 捏合看图 / 手掌旋转），
     若离线或外网 CDN 不可用则自动无缝切换为纯本地摄像头视觉手势引擎，确保任何网络下都能直接用手势控制；
  3. 支持上传多张本地照片挂上 3D 圣诞树、定制祝福语、八音盒圣诞音乐与圣诞实时倒计时；
  4. 仅使用 Python 3 标准库，无需安装任何第三方 Python 包。

用法：
  1. 本地运行（localhost 浏览器直接允许摄像头手势）：
       python3 christmas_tree_3d.py
  2. 导出为单个独立网页（拖入 https://app.netlify.com/drop 即可获得手机/电脑点开即用手势的 HTTPS 公开链接）：
       python3 christmas_tree_3d.py --export index.html
"""

from __future__ import annotations

import argparse
import http.server
import socket
import socketserver
import threading
import webbrowser
from pathlib import Path

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <title>Aurora Noël · 3D 粒子圣诞树（自动手势控制版）</title>
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    html, body {
      width: 100%;
      height: 100%;
      overflow: hidden;
      background: #040914;
      color: #f4f7fb;
      font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
      user-select: none;
      -webkit-user-select: none;
    }
    #scene {
      position: fixed;
      inset: 0;
      width: 100vw;
      height: 100vh;
      display: block;
      cursor: grab;
      touch-action: none;
    }
    #scene:active { cursor: grabbing; }

    /* 左上角标题与倒计时 */
    .hud-tl {
      position: fixed;
      top: 24px;
      left: 28px;
      z-index: 20;
      max-width: min(420px, 72vw);
      transition: opacity 0.35s ease;
    }
    .brand-tag {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 12px;
      letter-spacing: 2.2px;
      text-transform: uppercase;
      color: #8ee8d8;
      margin-bottom: 6px;
      text-shadow: 0 0 10px rgba(96, 232, 200, 0.45);
    }
    .main-title {
      font-family: "Georgia", "Times New Roman", "Palatino Linotype", serif;
      font-style: italic;
      font-weight: 500;
      font-size: clamp(28px, 4.2vw, 46px);
      line-height: 1.08;
      background: linear-gradient(120deg, #fff6dc 0%, #f8d889 48%, #9cf2de 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      filter: drop-shadow(0 0 18px rgba(248, 214, 132, 0.38));
      margin-bottom: 10px;
    }
    .greeting-line {
      font-size: clamp(13px, 1.4vw, 15px);
      color: rgba(245, 241, 228, 0.9);
      letter-spacing: 0.6px;
      margin-bottom: 12px;
      text-shadow: 0 1px 10px rgba(0, 0, 0, 0.7);
    }
    .countdown-row {
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
    }
    .countdown-pill {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      padding: 6px 12px;
      border-radius: 999px;
      background: rgba(8, 18, 32, 0.6);
      border: 1px solid rgba(152, 230, 214, 0.28);
      backdrop-filter: blur(10px);
      -webkit-backdrop-filter: blur(10px);
      font-size: 12px;
      color: #d8f4ee;
      font-variant-numeric: tabular-nums;
    }
    .pill-btn {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 6px 12px;
      border-radius: 999px;
      background: rgba(12, 22, 38, 0.64);
      border: 1px solid rgba(248, 216, 138, 0.36);
      color: #fce4a8;
      font-size: 12px;
      cursor: pointer;
      backdrop-filter: blur(10px);
      -webkit-backdrop-filter: blur(10px);
      transition: all 0.2s ease;
    }
    .pill-btn:hover {
      background: rgba(34, 52, 76, 0.84);
      border-color: rgba(255, 232, 168, 0.85);
      box-shadow: 0 0 14px rgba(248, 214, 130, 0.3);
    }
    .pill-btn.active {
      background: rgba(36, 118, 100, 0.68);
      border-color: rgba(140, 245, 218, 0.9);
      color: #e6fff9;
      box-shadow: 0 0 16px rgba(96, 232, 200, 0.42);
    }

    /* 顶部居中自动手势引导提示条（仅在浏览器拦截自动弹窗时显示，点一下即消失） */
    .gesture-banner {
      position: fixed;
      top: 22px;
      left: 50%;
      transform: translateX(-50%);
      z-index: 35;
      display: none;
      align-items: center;
      gap: 10px;
      padding: 10px 18px;
      border-radius: 999px;
      background: linear-gradient(120deg, rgba(16, 52, 62, 0.92), rgba(24, 38, 62, 0.92));
      border: 1px solid rgba(132, 248, 220, 0.72);
      color: #ecfff9;
      font-size: 13px;
      box-shadow: 0 10px 30px rgba(0, 0, 0, 0.45), 0 0 20px rgba(96, 232, 200, 0.3);
      cursor: pointer;
      backdrop-filter: blur(12px);
      animation: pulseGlow 2s infinite ease-in-out;
    }
    .gesture-banner.show { display: inline-flex; }
    @keyframes pulseGlow {
      0%, 100% { box-shadow: 0 8px 26px rgba(0,0,0,0.45), 0 0 14px rgba(96, 232, 200, 0.28); }
      50% { box-shadow: 0 8px 26px rgba(0,0,0,0.45), 0 0 26px rgba(132, 248, 220, 0.58); }
    }

    /* 右上角轻量控制区 */
    .hud-tr {
      position: fixed;
      top: 24px;
      right: 24px;
      z-index: 20;
      display: flex;
      align-items: center;
      gap: 8px;
      transition: opacity 0.35s ease;
    }

    /* 右侧悬浮竖向工具栏 */
    .hud-right-bar {
      position: fixed;
      right: 22px;
      top: 50%;
      transform: translateY(-50%);
      z-index: 20;
      display: flex;
      flex-direction: column;
      gap: 12px;
      transition: opacity 0.35s ease;
    }
    .dock-btn {
      width: 48px;
      height: 48px;
      border-radius: 14px;
      background: rgba(10, 20, 34, 0.64);
      border: 1px solid rgba(180, 224, 220, 0.24);
      color: #f4ebd2;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 2px;
      cursor: pointer;
      backdrop-filter: blur(12px);
      -webkit-backdrop-filter: blur(12px);
      transition: all 0.22s ease;
    }
    .dock-btn span.ico { font-size: 18px; line-height: 1; }
    .dock-btn span.lbl { font-size: 9px; opacity: 0.85; }
    .dock-btn:hover {
      transform: translateX(-2px);
      background: rgba(24, 42, 64, 0.82);
      border-color: rgba(248, 218, 146, 0.72);
    }
    .dock-btn.active {
      background: rgba(24, 112, 94, 0.78);
      border-color: rgba(132, 248, 220, 0.92);
      box-shadow: 0 0 18px rgba(104, 240, 208, 0.48);
      color: #ffffff;
    }

    /* 左下角状态栏 */
    .hud-bl {
      position: fixed;
      left: 24px;
      bottom: 22px;
      z-index: 20;
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;
    }
    .status-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: #7bf0d2;
      box-shadow: 0 0 10px #7bf0d2;
    }
    .status-dot.live {
      background: #4ade80;
      box-shadow: 0 0 12px #4ade80;
      animation: blinkDot 1.4s infinite;
    }
    @keyframes blinkDot {
      0%, 100% { opacity: 1; }
      50% { opacity: 0.35; }
    }

    /* 右下角实时手势状态胶囊 + 可展开迷你校准窗 */
    .hud-br {
      position: fixed;
      right: 22px;
      bottom: 22px;
      z-index: 20;
      display: flex;
      flex-direction: column;
      align-items: flex-end;
      gap: 8px;
      transition: opacity 0.35s ease;
    }
    .cam-preview-wrap {
      display: none;
      width: 156px;
      height: 117px;
      border-radius: 12px;
      overflow: hidden;
      border: 1px solid rgba(140, 245, 218, 0.55);
      background: rgba(4, 10, 20, 0.88);
      box-shadow: 0 10px 28px rgba(0, 0, 0, 0.55);
      position: relative;
    }
    .cam-preview-wrap.open { display: block; }
    #camPreviewCanvas {
      width: 100%;
      height: 100%;
      display: block;
    }
    .gesture-pills {
      display: flex;
      align-items: center;
      gap: 6px;
    }
    .gesture-chip {
      font-size: 11px;
      color: rgba(220, 242, 238, 0.88);
      background: rgba(8, 18, 32, 0.64);
      border: 1px solid rgba(152, 230, 214, 0.28);
      padding: 6px 11px;
      border-radius: 999px;
      backdrop-filter: blur(8px);
      cursor: pointer;
      transition: all 0.2s ease;
    }
    .gesture-chip.active {
      border-color: #ffd966;
      color: #ffe89e;
      background: rgba(58, 46, 16, 0.72);
    }

    /* 净化背景模式 */
    body.zen-mode .hud-tl,
    body.zen-mode .hud-tr,
    body.zen-mode .hud-right-bar,
    body.zen-mode .hud-br {
      opacity: 0;
      pointer-events: none;
    }

    /* 弹窗样式 */
    .modal-backdrop {
      position: fixed;
      inset: 0;
      z-index: 50;
      background: rgba(3, 8, 18, 0.72);
      backdrop-filter: blur(8px);
      display: none;
      align-items: center;
      justify-content: center;
      padding: 18px;
    }
    .modal-backdrop.open { display: flex; }
    .modal-card {
      width: min(560px, 94vw);
      max-height: 84vh;
      overflow-y: auto;
      background: linear-gradient(160deg, rgba(12, 24, 40, 0.96), rgba(7, 14, 26, 0.98));
      border: 1px solid rgba(164, 232, 216, 0.32);
      border-radius: 20px;
      padding: 22px;
      box-shadow: 0 24px 64px rgba(0, 0, 0, 0.65);
    }
    .modal-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 14px;
    }
    .modal-title { font-size: 17px; font-weight: 600; color: #fce4a8; }
    .close-btn {
      width: 30px; height: 30px; border-radius: 50%;
      border: 1px solid rgba(255, 255, 255, 0.18);
      background: rgba(255, 255, 255, 0.06);
      color: #d8e6ee; cursor: pointer; font-size: 16px;
    }
    .upload-zone {
      border: 1.5px dashed rgba(154, 232, 214, 0.45);
      border-radius: 14px;
      padding: 18px;
      text-align: center;
      background: rgba(20, 44, 58, 0.25);
      cursor: pointer;
      margin-bottom: 16px;
    }
    .upload-zone:hover { border-color: #fce4a8; background: rgba(34, 64, 78, 0.36); }
    .upload-zone p { font-size: 13px; color: #d6f2ec; margin-top: 6px; }
    .upload-zone small { font-size: 11px; color: rgba(210, 228, 232, 0.68); }
    .gallery-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(105px, 1fr));
      gap: 10px;
    }
    .thumb-item {
      position: relative; border-radius: 10px; overflow: hidden;
      background: #fff; padding: 5px 5px 18px 5px;
      box-shadow: 0 4px 12px rgba(0,0,0,0.35);
    }
    .thumb-item img {
      width: 100%; aspect-ratio: 1 / 1; object-fit: cover;
      border-radius: 5px; display: block;
    }
    .thumb-cap {
      font-size: 10px; color: #334155; text-align: center; margin-top: 4px;
      white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    }
    .thumb-del {
      position: absolute; top: 6px; right: 6px; width: 20px; height: 20px;
      border-radius: 50%; border: none; background: rgba(12, 18, 28, 0.78);
      color: #fff; font-size: 12px; cursor: pointer;
    }
    .field-group { margin-bottom: 12px; }
    .field-group label { display: block; font-size: 12px; color: #a6ded2; margin-bottom: 5px; }
    .field-group input {
      width: 100%; padding: 10px 12px; border-radius: 10px;
      border: 1px solid rgba(164, 232, 216, 0.3);
      background: rgba(6, 14, 24, 0.78); color: #fff; font-size: 14px; outline: none;
    }
    .primary-btn {
      width: 100%; padding: 10px 14px; border-radius: 10px; border: none;
      background: linear-gradient(120deg, #e8bf68, #7be0c8);
      color: #08131f; font-weight: 600; font-size: 14px; cursor: pointer; margin-top: 6px;
    }
    .toast {
      position: fixed;
      top: 76px;
      left: 50%;
      transform: translateX(-50%) translateY(-10px);
      z-index: 60;
      padding: 9px 16px;
      border-radius: 999px;
      background: rgba(12, 26, 42, 0.92);
      border: 1px solid rgba(248, 216, 138, 0.55);
      color: #fce4a8;
      font-size: 13px;
      opacity: 0;
      pointer-events: none;
      transition: all 0.25s ease;
      backdrop-filter: blur(10px);
    }
    .toast.show { opacity: 1; transform: translateX(-50%) translateY(0); }

    #camVideo { display: none; }

    @media (max-width: 640px) {
      .hud-tl { top: 14px; left: 14px; }
      .hud-tr { top: 14px; right: 14px; }
      .hud-right-bar { right: 12px; gap: 9px; }
      .dock-btn { width: 42px; height: 42px; border-radius: 12px; }
      .hud-bl { left: 12px; bottom: 14px; }
      .hud-br { right: 12px; bottom: 56px; }
      .cam-preview-wrap { width: 116px; height: 87px; }
    }
    /* --- 手机优化 v2 --- */
    html, body { height: 100vh; height: 100dvh; }
    .mobile-controls { display: none; }
    .touch-hint { display: none; }
    .wechat-tip { display: none; position: fixed; top: calc(64px + env(safe-area-inset-top, 0px)); left: 50%; transform: translateX(-50%); z-index: 34; width: min(92vw, 420px); text-align: center; font-size: 12px; line-height: 1.6; color: #fce4a8; background: rgba(12, 26, 42, 0.92); border: 1px solid rgba(248, 216, 138, 0.55); border-radius: 12px; padding: 10px 12px; }
    .wechat-tip.show { display: block; }
    @media (pointer: coarse), (max-width: 640px) {
      .mobile-controls { display: flex; position: fixed; left: 50%; bottom: calc(10px + env(safe-area-inset-bottom, 0px)); transform: translateX(-50%); z-index: 30; gap: 8px; }
      .mobile-controls button { padding: 11px 14px; border-radius: 999px; border: 1px solid rgba(132, 248, 220, 0.6); background: rgba(8, 18, 32, 0.78); color: #ecfff9; font-size: 14px; backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px); }
      .mobile-controls button:active { background: rgba(36, 118, 100, 0.8); }
      .touch-hint { display: block; position: fixed; left: 50%; bottom: calc(62px + env(safe-area-inset-bottom, 0px)); transform: translateX(-50%); z-index: 20; white-space: nowrap; font-size: 12px; color: rgba(220, 242, 238, 0.85); background: rgba(8, 18, 32, 0.55); padding: 6px 12px; border-radius: 999px; pointer-events: none; max-width: 94vw; overflow: hidden; text-overflow: ellipsis; }
      .hud-br { bottom: calc(108px + env(safe-area-inset-bottom, 0px)); }
      .hud-bl { bottom: calc(108px + env(safe-area-inset-bottom, 0px)); }
      .gesture-banner { max-width: 92vw; white-space: normal; text-align: center; top: calc(12px + env(safe-area-inset-top, 0px)); font-size: 12px; line-height: 1.5; }
    }
  </style>
</head>
<body>
  <canvas id="scene"></canvas>
  <video id="camVideo" playsinline autoplay muted></video>

  <!-- 若浏览器拦截自动弹窗，点此一键授权手势 -->
  <div class="gesture-banner" id="gestureBanner">
    <span>✋ 点击此处授权摄像头，即可直接用手势控制圣诞树</span>
  </div>

  <div class="wechat-tip" id="wechatTip">微信里摄像头用不了手势，点右上角···，选择“在浏览器中打开”，再点手势按钮就能用。现在手指拖动、点下面按钮也能玩 🎄</div>

  <!-- 左上角标题与倒计时 -->
  <div class="hud-tl">
    <div class="brand-tag">❄ Aurora Noël</div>
    <h1 class="main-title">Merry Christmas</h1>
    <div class="greeting-line" id="greetingText">愿今夜的星光，落满你身旁。</div>
    <div class="countdown-row">
      <div class="countdown-pill" id="countdownText">距离圣诞节 -- 天 -- 时 -- 分 -- 秒</div>
      <button class="pill-btn" id="editGreetingBtn">✎ 定制祝福</button>
    </div>
  </div>

  <!-- 右上角状态控制 -->
  <div class="hud-tr">
    <button class="pill-btn" id="scatterToggleBtn">✦ 散开星空</button>
    <button class="pill-btn" id="musicBtn">♪ 音乐</button>
    <button class="pill-btn" id="fsBtn" title="全屏">⛶</button>
  </div>

  <!-- 右侧悬浮竖向工具栏 -->
  <div class="hud-right-bar">
    <button class="dock-btn" id="replayBtn" title="重播聚合">
      <span class="ico">↺</span>
      <span class="lbl">重播</span>
    </button>
    <button class="dock-btn" id="galleryBtn" title="上传与管理照片">
      <span class="ico">🖼</span>
      <span class="lbl">画廊</span>
    </button>
    <button class="dock-btn" id="gestureBtn" title="开启或关闭手势控制">
      <span class="ico">✋</span>
      <span class="lbl">手势</span>
    </button>
    <button class="dock-btn" id="shareBtn" title="分享给朋友">
      <span class="ico">↗</span>
      <span class="lbl">分享</span>
    </button>
  </div>

  <!-- 左下角状态栏 -->
  <div class="hud-bl">
    <div class="countdown-pill" id="modeStatusPill">
      <span class="status-dot" id="statusDot"></span>
      <span id="modeStatusText">正在自动启动摄像头手势控制…</span>
    </div>
    <button class="pill-btn" id="zenBtn">✧ 净化背景</button>
  </div>

  <!-- 右下角实时手势状态 + 可展开迷你镜头校准窗 -->
  <div class="hud-br">
    <div class="cam-preview-wrap" id="camPreviewWrap">
      <canvas id="camPreviewCanvas" width="156" height="117"></canvas>
    </div>
    <div class="gesture-pills">
      <button class="gesture-chip" id="togglePreviewBtn" title="显示或隐藏手势校准小窗">📷 校准窗</button>
      <div class="gesture-chip" id="gestureLiveBadge">✋ 张开散开 · ✊ 握拳聚合 · 👌 捏合看图</div>
    </div>
  </div>

  <!-- 手机触控兜底 -->
  <div class="touch-hint" id="touchHint">👆 拖动旋转 · 双指捏合散开/聚合 · 点照片放大</div>
  <div class="mobile-controls" id="mobileControls">
    <button type="button" id="mScatterBtn">✦ 散开</button>
    <button type="button" id="mGatherBtn">🎄 聚合</button>
    <button type="button" id="mSpinBtn">↻ 转一圈</button>
    <button type="button" id="mGalleryBtn">🖼 照片</button>
  </div>

  <!-- 回忆画廊弹窗 -->
  <div class="modal-backdrop" id="galleryModal">
    <div class="modal-card">
      <div class="modal-head">
        <div class="modal-title">✨ 回忆画廊 · 上传照片挂上圣诞树</div>
        <button class="close-btn" data-close="galleryModal">×</button>
      </div>
      <div class="upload-zone" id="uploadZone">
        <div style="font-size:26px;">📸</div>
        <p>点击选择照片，或将多张照片拖到这里</p>
        <small>支持 JPG / PNG / WebP，上传后自动以发光拍立得相框环绕圣诞树</small>
        <input type="file" id="photoInput" accept="image/*" multiple style="display:none;" />
      </div>
      <div class="gallery-grid" id="galleryGrid"></div>
    </div>
  </div>

  <!-- 定制祝福弹窗 -->
  <div class="modal-backdrop" id="greetingModal">
    <div class="modal-card" style="max-width: 420px;">
      <div class="modal-head">
        <div class="modal-title">🎁 定制你的专属圣诞祝福</div>
        <button class="close-btn" data-close="greetingModal">×</button>
      </div>
      <div class="field-group">
        <label>收礼人称呼（可留空）</label>
        <input type="text" id="recipientInput" placeholder="例如：小鹿 / 最好的朋友" maxlength="16" />
      </div>
      <div class="field-group">
        <label>祝福语</label>
        <input type="text" id="messageInput" value="愿今夜的星光，落满你身旁。" maxlength="40" />
      </div>
      <button class="primary-btn" id="saveGreetingBtn">保存并更新页面</button>
    </div>
  </div>

  <div class="toast" id="toast"></div>

  <script>
    (() => {
      const canvas = document.getElementById("scene");
      const ctx = canvas.getContext("2d");
      const previewCanvas = document.getElementById("camPreviewCanvas");
      const pctx = previewCanvas.getContext("2d");

      let W = 0, H = 0, DPR = Math.min(window.devicePixelRatio || 1, 2);

      // 3D 状态
      let rotY = 0.25, targetRotY = 0.25;
      let pitch = 0.14, targetPitch = 0.14;
      let scatter = 0, targetScatter = 0;
      let focusedPhotoIdx = -1;
      let isDragging = false, lastPtrX = 0, lastPtrY = 0, ptrDownX = 0, ptrDownY = 0;
      let autoRotate = true;

      // 手势光标与双引擎状态
      let handCursor = { active: false, x: 0, y: 0, pinch: false };
      let gestureEnabled = false;
      let gestureEngine = "none"; // "mediapipe" | "local_cv" | "none"
      let gestureStream = null;
      let showPreview = false;

      // 手机优化 v2：检测微信 / 无摄像头环境，绝不让手势失败 = 页面不能用
      const isCoarsePointer = window.matchMedia && window.matchMedia("(pointer: coarse)").matches;
      const isMobileUA = /Mobi|Android|iPhone|iPad|iPod/i.test(navigator.userAgent || "");
      const isMobile = isCoarsePointer || isMobileUA;
      const isWeChat = /MicroMessenger/i.test(navigator.userAgent || "");
      const cameraSupported = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia);

      // 手势防抖状态机（避免手抖误触）
      let pendingGesture = "";
      let pendingCount = 0;
      let confirmedGesture = "";

      let toastTimer = null;
      function showToast(msg) {
        const el = document.getElementById("toast");
        el.textContent = msg;
        el.classList.add("show");
        clearTimeout(toastTimer);
        toastTimer = setTimeout(() => el.classList.remove("show"), 2600);
      }

      function setModeStatus(text, isLive = false) {
        document.getElementById("modeStatusText").textContent = text;
        document.getElementById("statusDot").classList.toggle("live", isLive || gestureEnabled);
      }

      function loadGreetingFromHash() {
        try {
          const hash = window.location.hash.slice(1);
          if (!hash) return;
          const params = new URLSearchParams(hash);
          const to = params.get("to") || "";
          const msg = params.get("msg") || "愿今夜的星光，落满你身旁。";
          document.getElementById("recipientInput").value = to;
          document.getElementById("messageInput").value = msg;
          applyGreetingText(to, msg);
        } catch (_) {}
      }

      function applyGreetingText(to, msg) {
        const cleanTo = to.trim();
        const cleanMsg = msg.trim() || "愿今夜的星光，落满你身旁。";
        document.getElementById("greetingText").textContent =
          cleanTo ? `${cleanTo}，${cleanMsg}` : cleanMsg;
      }

      function updateCountdown() {
        const now = new Date();
        let target = new Date(now.getFullYear(), 11, 25, 0, 0, 0);
        if (now > target) target = new Date(now.getFullYear() + 1, 11, 25, 0, 0, 0);
        const diff = Math.max(0, target - now);
        const d = Math.floor(diff / 86400000);
        const h = Math.floor((diff % 86400000) / 3600000);
        const m = Math.floor((diff % 3600000) / 60000);
        const s = Math.floor((diff % 60000) / 1000);
        const pad = (n) => String(n).padStart(2, "0");
        document.getElementById("countdownText").textContent =
          `${d} 天 ${pad(h)} 时 ${pad(m)} 分 ${pad(s)} 秒`;
      }
      setInterval(updateCountdown, 1000);
      updateCountdown();

      // 内置 5 张可爱节日拍立得卡片
      function makeDefaultPhoto(kind, caption) {
        const c = document.createElement("canvas");
        c.width = 240; c.height = 240;
        const g = c.getContext("2d");
        if (kind === "duck") {
          const bg = g.createLinearGradient(0, 0, 0, 240);
          bg.addColorStop(0, "#1c3354"); bg.addColorStop(1, "#38688c");
          g.fillStyle = bg; g.fillRect(0, 0, 240, 240);
          g.fillStyle = "rgba(255,255,255,0.65)";
          for (let i = 0; i < 24; i++) {
            g.beginPath(); g.arc((i * 47) % 240, (i * 71) % 220, 2 + (i % 3), 0, Math.PI * 2); g.fill();
          }
          g.fillStyle = "#ffd94a";
          g.beginPath(); g.ellipse(120, 155, 52, 42, 0, 0, Math.PI * 2); g.fill();
          g.beginPath(); g.arc(120, 102, 36, 0, Math.PI * 2); g.fill();
          g.fillStyle = "#ff8533";
          g.beginPath(); g.ellipse(120, 112, 14, 8, 0, 0, Math.PI * 2); g.fill();
          g.fillStyle = "#1f2937";
          g.beginPath(); g.arc(106, 97, 4.5, 0, Math.PI * 2); g.arc(134, 97, 4.5, 0, Math.PI * 2); g.fill();
          g.fillStyle = "rgba(255, 120, 140, 0.55)";
          g.beginPath(); g.ellipse(97, 108, 7, 4, 0, 0, Math.PI * 2); g.ellipse(143, 108, 7, 4, 0, 0, Math.PI * 2); g.fill();
          g.fillStyle = "#e03e4d";
          g.beginPath(); g.moveTo(90, 74); g.quadraticCurveTo(120, 20, 158, 68); g.closePath(); g.fill();
          g.fillStyle = "#fff";
          g.beginPath(); g.roundRect(84, 66, 72, 14, 7); g.fill();
          g.beginPath(); g.arc(158, 66, 8, 0, Math.PI * 2); g.fill();
        } else if (kind === "aurora") {
          const bg = g.createLinearGradient(0, 0, 0, 240);
          bg.addColorStop(0, "#071426"); bg.addColorStop(0.55, "#15575c"); bg.addColorStop(1, "#0d2036");
          g.fillStyle = bg; g.fillRect(0, 0, 240, 240);
          g.strokeStyle = "rgba(128, 252, 212, 0.7)"; g.lineWidth = 18; g.filter = "blur(8px)";
          g.beginPath(); g.moveTo(-10, 110); g.bezierCurveTo(70, 50, 150, 140, 250, 70); g.stroke();
          g.filter = "none";
          g.fillStyle = "#081420";
          g.beginPath(); g.moveTo(0, 240); g.lineTo(70, 165); g.lineTo(140, 205); g.lineTo(205, 155); g.lineTo(240, 240); g.fill();
          g.fillStyle = "#ffe9a8"; g.beginPath(); g.arc(185, 52, 14, 0, Math.PI * 2); g.fill();
        } else if (kind === "cabin") {
          const bg = g.createLinearGradient(0, 0, 0, 240);
          bg.addColorStop(0, "#13213c"); bg.addColorStop(1, "#2c4263");
          g.fillStyle = bg; g.fillRect(0, 0, 240, 240);
          g.fillStyle = "#e6f0f8"; g.beginPath(); g.ellipse(120, 225, 150, 50, 0, 0, Math.PI * 2); g.fill();
          g.fillStyle = "#6e432c"; g.fillRect(72, 128, 96, 68);
          g.fillStyle = "#b8323e";
          g.beginPath(); g.moveTo(56, 134); g.lineTo(120, 82); g.lineTo(184, 134); g.closePath(); g.fill();
          g.fillStyle = "#ffdf85"; g.fillRect(92, 148, 22, 22); g.fillRect(126, 148, 22, 22);
        } else if (kind === "cocoa") {
          const bg = g.createLinearGradient(0, 0, 240, 240);
          bg.addColorStop(0, "#4c1724"); bg.addColorStop(1, "#1f0c18");
          g.fillStyle = bg; g.fillRect(0, 0, 240, 240);
          g.fillStyle = "#d93b48"; g.beginPath(); g.roundRect(68, 108, 96, 84, 16); g.fill();
          g.strokeStyle = "#d93b48"; g.lineWidth = 10;
          g.beginPath(); g.arc(166, 148, 20, -Math.PI/2, Math.PI/2); g.stroke();
          g.fillStyle = "#fff";
          g.beginPath(); g.arc(96, 104, 14, 0, Math.PI * 2); g.arc(118, 98, 16, 0, Math.PI * 2); g.arc(140, 106, 13, 0, Math.PI * 2); g.fill();
        } else {
          const bg = g.createLinearGradient(0, 0, 240, 240);
          bg.addColorStop(0, "#123244"); bg.addColorStop(1, "#2a1f48");
          g.fillStyle = bg; g.fillRect(0, 0, 240, 240);
          g.fillStyle = "#ffe596";
          for (let i = 0; i < 18; i++) {
            g.beginPath(); g.arc((i * 53 + 20) % 220, (i * 37 + 18) % 210, 2 + (i % 4), 0, Math.PI * 2); g.fill();
          }
          g.fillStyle = "#f9d678"; g.font = "bold 46px Georgia, serif"; g.textAlign = "center";
          g.fillText("2026", 120, 128);
          g.font = "15px sans-serif"; g.fillStyle = "#b5f3e6"; g.fillText("Merry & Bright", 120, 162);
        }
        const img = new Image();
        img.src = c.toDataURL("image/png");
        return { img, src: img.src, caption };
      }

      const photos = [
        makeDefaultPhoto("duck", "冬日小黄鸭"),
        makeDefaultPhoto("aurora", "极光之夜"),
        makeDefaultPhoto("cabin", "雪夜木屋"),
        makeDefaultPhoto("cocoa", "暖心热可可"),
        makeDefaultPhoto("wish", "星愿 2026"),
      ];

      const treeParticles = [];
      const spiralParticles = [];
      const ornaments = [];
      const gifts = [];
      const skyStars = [];
      const snowFlakes = [];
      let photoNodes = [];
      let bgOffscreen = null;

      function rebuildPhotoNodes() {
        const count = Math.max(1, photos.length);
        photoNodes = photos.map((p, i) => {
          const frac = (i + 0.5) / count;
          const y = -110 + frac * 220;
          const treeR = 45 + frac * 115;
          const angle = i * 2.25 + 0.5;
          const sDist = 260 + (i % 3) * 65;
          return {
            photo: p,
            tx: Math.cos(angle) * (treeR + 26),
            ty: y,
            tz: Math.sin(angle) * (treeR + 26),
            sx: Math.cos(angle + 0.4) * sDist,
            sy: (frac - 0.5) * 280,
            sz: Math.sin(angle + 0.4) * sDist,
            screenX: 0, screenY: 0, screenSize: 0, zoom: 0
          };
        });
      }

      function initSceneObjects() {
        treeParticles.length = 0; spiralParticles.length = 0;
        ornaments.length = 0; gifts.length = 0;

        for (let i = 0; i < 110; i++) {
          const y = 138 + Math.random() * 68, r = Math.random() * 17, a = Math.random() * Math.PI * 2;
          treeParticles.push({
            tx: Math.cos(a) * r, ty: y, tz: Math.sin(a) * r,
            sx: Math.cos(a) * r * 1.1, sy: y, sz: Math.sin(a) * r * 1.1,
            size: 2.2 + Math.random() * 1.6, color: [148, 92, 54], phase: Math.random() * 6.28
          });
        }
        for (let i = 0; i < 1150; i++) {
          const h = Math.pow(Math.random(), 0.78);
          const y = -175 + h * 318;
          const tierWave = 1 + 0.14 * Math.sin(h * Math.PI * 10);
          const maxR = (10 + h * 158) * tierWave;
          const r = maxR * Math.sqrt(0.28 + 0.72 * Math.random());
          const a = Math.random() * Math.PI * 2;
          const sa = a + (Math.random() - 0.5) * 0.9;
          const sr = 190 + Math.random() * 290;
          const sy = (Math.random() - 0.5) * 380;
          const gTone = Math.random();
          const col = gTone < 0.52 ? [48, 212, 128] : gTone < 0.84 ? [92, 238, 168] : [235, 250, 224];
          treeParticles.push({
            tx: Math.cos(a) * r, ty: y, tz: Math.sin(a) * r,
            sx: Math.cos(sa) * sr, sy, sz: Math.sin(sa) * sr,
            size: 1.4 + Math.random() * 2.4, color: col, phase: Math.random() * 6.28
          });
        }
        for (let strand = 0; strand < 2; strand++) {
          const offset = strand * Math.PI, steps = 175;
          for (let i = 0; i < steps; i++) {
            const t = i / steps, y = -168 + t * 310, r = 14 + t * 164, a = t * Math.PI * 9.5 + offset;
            spiralParticles.push({
              tx: Math.cos(a) * r, ty: y, tz: Math.sin(a) * r,
              sx: Math.cos(a) * r * 1.12, sy: y, sz: Math.sin(a) * r * 1.12,
              size: 1.8 + (i % 3 === 0 ? 1.5 : 0.6), phase: t * 14 + strand
            });
          }
        }
        const ornPalette = [[255, 76, 92], [255, 212, 108], [238, 246, 255]];
        for (let i = 0; i < 42; i++) {
          const h = 0.14 + Math.random() * 0.82, y = -170 + h * 310;
          const r = (12 + h * 156) * 0.98, a = Math.random() * Math.PI * 2, sr = 210 + Math.random() * 220;
          ornaments.push({
            tx: Math.cos(a) * r, ty: y, tz: Math.sin(a) * r,
            sx: Math.cos(a + 0.3) * sr, sy: (Math.random() - 0.5) * 320, sz: Math.sin(a + 0.3) * sr,
            radius: 4.5 + Math.random() * 3.2, color: ornPalette[i % 3]
          });
        }
        const giftStyles = [
          { box: "#d63242", ribbon: "#f9d982" },
          { box: "#248f5a", ribbon: "#ffe296" },
          { box: "#edf2f7", ribbon: "#d93644" },
          { box: "#e2a63b", ribbon: "#fff4d6" }
        ];
        for (let i = 0; i < 18; i++) {
          const a = (i / 18) * Math.PI * 2 + (i % 2) * 0.16, r = 72 + (i % 3) * 38;
          const s = 18 + (i % 3) * 6, sr = 230 + Math.random() * 190;
          gifts.push({
            tx: Math.cos(a) * r, ty: 186 + (i % 2) * 8, tz: Math.sin(a) * r,
            sx: Math.cos(a) * sr, sy: 110 + (Math.random() - 0.5) * 260, sz: Math.sin(a) * sr,
            size: s, style: giftStyles[i % 4]
          });
        }
        rebuildPhotoNodes();
      }

      function initSkyAndSnow() {
        skyStars.length = 0; snowFlakes.length = 0;
        for (let i = 0; i < 150; i++) {
          skyStars.push({ x: Math.random() * W, y: Math.random() * H * 0.72, r: 0.6 + Math.random() * 1.5, phase: Math.random() * 6.28, speed: 1.2 + Math.random() * 2.2 });
        }
        for (let i = 0; i < 95; i++) {
          snowFlakes.push({ x: Math.random() * W, y: Math.random() * H, r: 1.0 + Math.random() * 2.4, vx: -8 + Math.random() * 16, vy: 18 + Math.random() * 34, alpha: 0.35 + Math.random() * 0.55 });
        }
      }

      function buildBackdrop() {
        const off = document.createElement("canvas");
        off.width = Math.max(1, Math.floor(W)); off.height = Math.max(1, Math.floor(H));
        const g = off.getContext("2d");
        const sky = g.createLinearGradient(0, 0, 0, H);
        sky.addColorStop(0.0, "#020612"); sky.addColorStop(0.48, "#071528");
        sky.addColorStop(0.74, "#0b1e34"); sky.addColorStop(1.0, "#060e1c");
        g.fillStyle = sky; g.fillRect(0, 0, W, H);

        const horizonY = H * 0.76;
        g.fillStyle = "#0a1728";
        g.beginPath(); g.moveTo(0, horizonY + 30);
        const peaks = [[0.08,-75],[0.18,-32],[0.30,-96],[0.43,-40],[0.57,-84],[0.71,-36],[0.85,-104],[0.96,-48],[1.0,-25]];
        for (const [px, py] of peaks) g.lineTo(W * px, horizonY + py);
        g.lineTo(W, H); g.lineTo(0, H); g.closePath(); g.fill();

        g.fillStyle = "#06101d";
        const treeCount = Math.max(24, Math.floor(W / 32));
        for (let i = 0; i <= treeCount; i++) {
          const x = (i / treeCount) * W, th = 18 + ((i * 29) % 26);
          g.beginPath(); g.moveTo(x, horizonY + 18 - th); g.lineTo(x - 10, horizonY + 18); g.lineTo(x + 10, horizonY + 18); g.closePath(); g.fill();
        }
        const ground = g.createLinearGradient(0, horizonY + 10, 0, H);
        ground.addColorStop(0.0, "rgba(18, 36, 56, 0.92)");
        ground.addColorStop(0.45, "rgba(10, 22, 36, 0.96)");
        ground.addColorStop(1.0, "rgba(5, 11, 20, 1)");
        g.fillStyle = ground; g.fillRect(0, horizonY + 10, W, H - horizonY);
        return off;
      }

      function drawAtmosphere(t) {
        if (bgOffscreen) ctx.drawImage(bgOffscreen, 0, 0, W, H);
        for (const s of skyStars) {
          const a = 0.25 + 0.75 * (0.5 + 0.5 * Math.sin(t * s.speed + s.phase));
          ctx.fillStyle = `rgba(225, 242, 255, ${a * 0.85})`;
          ctx.beginPath(); ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2); ctx.fill();
        }
        ctx.save();
        ctx.globalCompositeOperation = "lighter";
        for (let band = 0; band < 3; band++) {
          const yBase = H * (0.24 + band * 0.085);
          const grad = ctx.createLinearGradient(0, yBase - 85, 0, yBase + 95);
          if (band === 0) {
            grad.addColorStop(0, "rgba(32,220,178,0)"); grad.addColorStop(0.48, "rgba(44,232,186,0.16)"); grad.addColorStop(1, "rgba(24,150,210,0)");
          } else if (band === 1) {
            grad.addColorStop(0, "rgba(64,210,224,0)"); grad.addColorStop(0.5, "rgba(58,224,198,0.13)"); grad.addColorStop(1, "rgba(44,128,215,0)");
          } else {
            grad.addColorStop(0, "rgba(92,242,182,0)"); grad.addColorStop(0.5, "rgba(86,236,176,0.09)"); grad.addColorStop(1, "rgba(28,120,180,0)");
          }
          ctx.fillStyle = grad;
          ctx.beginPath(); ctx.moveTo(0, yBase + 90);
          for (let x = 0; x <= W; x += 28) {
            const wave = Math.sin(x * 0.0042 + t * (0.42 + band * 0.12) + band * 1.9) * 34 + Math.cos(x * 0.0085 - t * 0.28 + band) * 16;
            ctx.lineTo(x, yBase + wave - 55);
          }
          ctx.lineTo(W, yBase + 95); ctx.closePath(); ctx.fill();
        }
        ctx.restore();

        const mx = W * 0.86, my = H * 0.16, mr = Math.min(W, H) * 0.026;
        ctx.save();
        const moonGlow = ctx.createRadialGradient(mx, my, 2, mx, my, mr * 3.8);
        moonGlow.addColorStop(0, "rgba(255,244,206,0.45)"); moonGlow.addColorStop(1, "rgba(255,244,206,0)");
        ctx.fillStyle = moonGlow; ctx.beginPath(); ctx.arc(mx, my, mr * 3.8, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = "#fff3cc"; ctx.beginPath(); ctx.arc(mx, my, mr, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = "#040d1d"; ctx.beginPath(); ctx.arc(mx + mr * 0.36, my - mr * 0.24, mr * 0.88, 0, Math.PI * 2); ctx.fill();
        ctx.restore();

        const gx = W * 0.5, gy = H * 0.79;
        const glowW = Math.min(W * 0.46, 360) * (1 - scatter * 0.35);
        ctx.save(); ctx.translate(gx, gy); ctx.scale(1, 0.28);
        const gGlow = ctx.createRadialGradient(0, 0, 8, 0, 0, glowW);
        gGlow.addColorStop(0, "rgba(255,198,96,0.48)"); gGlow.addColorStop(0.45, "rgba(248,152,62,0.20)"); gGlow.addColorStop(1, "rgba(248,140,48,0)");
        ctx.fillStyle = gGlow; ctx.beginPath(); ctx.arc(0, 0, glowW, 0, Math.PI * 2); ctx.fill();
        ctx.restore();
      }

      function project3D(x, y, z, scale3D) {
        const cosY = Math.cos(rotY), sinY = Math.sin(rotY);
        const x1 = x * cosY - z * sinY, z1 = x * sinY + z * cosY;
        const cosP = Math.cos(pitch), sinP = Math.sin(pitch);
        const y2 = y * cosP - z1 * sinP, z2 = y * sinP + z1 * cosP;
        const fov = 680, persp = fov / Math.max(120, fov + z2 + 340);
        return { x: W * 0.5 + x1 * persp * scale3D, y: H * 0.52 + y2 * persp * scale3D, z: z2, scale: persp * scale3D };
      }

      function lerp(a, b, t) { return a + (b - a) * t; }

      function drawTopStar(p, t) {
        const R = 24 * p.scale * (0.92 + 0.1 * Math.sin(t * 3.2)), r = R * 0.44;
        ctx.save(); ctx.translate(p.x, p.y);
        const halo = ctx.createRadialGradient(0, 0, 2, 0, 0, R * 2.8);
        halo.addColorStop(0, "rgba(255,248,200,0.95)"); halo.addColorStop(0.35, "rgba(255,214,102,0.45)"); halo.addColorStop(1, "rgba(255,192,64,0)");
        ctx.fillStyle = halo; ctx.beginPath(); ctx.arc(0, 0, R * 2.8, 0, Math.PI * 2); ctx.fill();
        ctx.beginPath();
        for (let i = 0; i < 10; i++) {
          const ang = -Math.PI / 2 + (i * Math.PI) / 5, rad = i % 2 === 0 ? R : r;
          const sx = Math.cos(ang) * rad, sy = Math.sin(ang) * rad;
          if (i === 0) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
        }
        ctx.closePath(); ctx.fillStyle = "#fff1b2";
        ctx.shadowColor = "rgba(255,214,104,0.95)"; ctx.shadowBlur = 18; ctx.fill();
        ctx.restore();
      }

      function drawPhotoCard(node, p, isFocused) {
        const baseW = 54 * p.scale, targetW = Math.min(W * 0.56, H * 0.46, 300);
        const w = lerp(baseW, targetW, node.zoom), h = w * 1.18;
        const x = lerp(p.x, W * 0.5, node.zoom), y = lerp(p.y, H * 0.5, node.zoom);
        node.screenX = x; node.screenY = y; node.screenSize = Math.max(w, h);
        ctx.save(); ctx.translate(x, y);
        const pad = w * 0.08;
        ctx.shadowColor = isFocused ? "rgba(255,224,138,0.95)" : "rgba(255,232,178,0.65)";
        ctx.shadowBlur = isFocused ? 28 : 14;
        ctx.fillStyle = "#fffdf8"; ctx.strokeStyle = "rgba(250,218,146,0.85)";
        ctx.lineWidth = Math.max(1, w * 0.018);
        ctx.beginPath(); ctx.roundRect(-w / 2, -h / 2, w, h, Math.max(3, w * 0.045)); ctx.fill(); ctx.stroke();
        ctx.shadowBlur = 0;
        const imgW = w - pad * 2, imgH = imgW;
        if (node.photo.img && node.photo.img.complete) {
          ctx.save();
          ctx.beginPath(); ctx.roundRect(-imgW / 2, -h / 2 + pad, imgW, imgH, Math.max(2, w * 0.025)); ctx.clip();
          const iw = node.photo.img.naturalWidth || 1, ih = node.photo.img.naturalHeight || 1;
          const side = Math.min(iw, ih);
          ctx.drawImage(node.photo.img, (iw - side) / 2, (ih - side) / 2, side, side, -imgW / 2, -h / 2 + pad, imgW, imgH);
          ctx.restore();
        }
        if (w > 46 && node.photo.caption) {
          ctx.fillStyle = "#475569"; ctx.font = `${Math.max(9, Math.round(w * 0.075))}px "PingFang SC", sans-serif`;
          ctx.textAlign = "center"; ctx.textBaseline = "middle";
          ctx.fillText(node.photo.caption, 0, h / 2 - (h - imgH - pad) * 0.45, imgW);
        }
        ctx.restore();
      }

      function drawGift(g, p) {
        const s = g.size * p.scale;
        if (s < 3) return;
        ctx.save(); ctx.translate(p.x, p.y);
        ctx.shadowColor = "rgba(255,214,130,0.35)"; ctx.shadowBlur = 8;
        ctx.fillStyle = g.style.box;
        ctx.beginPath(); ctx.roundRect(-s / 2, -s / 2, s, s * 0.88, Math.max(2, s * 0.12)); ctx.fill();
        ctx.fillStyle = g.style.ribbon;
        ctx.fillRect(-s * 0.11, -s / 2, s * 0.22, s * 0.88);
        ctx.fillRect(-s / 2, -s * 0.14, s, s * 0.18);
        ctx.strokeStyle = g.style.ribbon; ctx.lineWidth = Math.max(1.2, s * 0.09);
        ctx.beginPath();
        ctx.ellipse(-s * 0.16, -s * 0.56, s * 0.15, s * 0.09, -0.35, 0, Math.PI * 2);
        ctx.ellipse(s * 0.16, -s * 0.56, s * 0.15, s * 0.09, 0.35, 0, Math.PI * 2);
        ctx.stroke(); ctx.restore();
      }

      let prevTime = performance.now();
      function animate(now) {
        const dt = Math.min(0.05, (now - prevTime) / 1000);
        prevTime = now;
        const t = now / 1000;

        if (autoRotate && !isDragging && focusedPhotoIdx === -1 && !handCursor.active) {
          targetRotY += dt * (0.34 - scatter * 0.14);
        }
        rotY = lerp(rotY, targetRotY, Math.min(1, dt * 6.5));
        pitch = lerp(pitch, targetPitch, Math.min(1, dt * 6.5));
        scatter = lerp(scatter, targetScatter, Math.min(1, dt * 4.2));

        const scale3D = Math.min(W, H) / 560;
        drawAtmosphere(t);

        const drawList = [];
        for (const tp of treeParticles) {
          const p = project3D(lerp(tp.tx, tp.sx, scatter), lerp(tp.ty, tp.sy, scatter), lerp(tp.tz, tp.sz, scatter), scale3D);
          drawList.push({ type: "particle", z: p.z, p, tp });
        }
        for (const sp of spiralParticles) {
          const p = project3D(lerp(sp.tx, sp.sx, scatter), lerp(sp.ty, sp.sy, scatter), lerp(sp.tz, sp.sz, scatter), scale3D);
          drawList.push({ type: "spiral", z: p.z, p, sp });
        }
        for (const orn of ornaments) {
          const p = project3D(lerp(orn.tx, orn.sx, scatter), lerp(orn.ty, orn.sy, scatter), lerp(orn.tz, orn.sz, scatter), scale3D);
          drawList.push({ type: "ornament", z: p.z, p, orn });
        }
        for (const g of gifts) {
          const p = project3D(lerp(g.tx, g.sx, scatter), lerp(g.ty, g.sy, scatter), lerp(g.tz, g.sz, scatter), scale3D);
          drawList.push({ type: "gift", z: p.z, p, g });
        }
        photoNodes.forEach((node, idx) => {
          const isFocused = idx === focusedPhotoIdx;
          node.zoom = lerp(node.zoom, isFocused ? 1 : 0, Math.min(1, dt * 7.5));
          const p = project3D(lerp(node.tx, node.sx, scatter), lerp(node.ty, node.sy, scatter) + Math.sin(t * 1.8 + idx) * 5, lerp(node.tz, node.sz, scatter), scale3D);
          drawList.push({ type: "photo", z: isFocused ? -9999 : p.z, p, node, isFocused });
        });
        const topP = project3D(0, -188, 0, scale3D);
        drawList.push({ type: "star", z: topP.z - 20, p: topP });
        drawList.sort((a, b) => b.z - a.z);

        for (const item of drawList) {
          if (item.type === "particle") {
            const { p, tp } = item;
            const tw = 0.65 + 0.35 * Math.sin(t * 2.6 + tp.phase);
            ctx.fillStyle = `rgba(${tp.color[0]},${tp.color[1]},${tp.color[2]},${tw * 0.9})`;
            ctx.beginPath(); ctx.arc(p.x, p.y, Math.max(0.8, tp.size * p.scale), 0, Math.PI * 2); ctx.fill();
          } else if (item.type === "spiral") {
            const { p, sp } = item;
            const tw = 0.68 + 0.32 * Math.sin(t * 4.0 + sp.phase);
            const r = Math.max(1.1, sp.size * p.scale);
            ctx.fillStyle = `rgba(255,210,108,${tw * 0.25})`;
            ctx.beginPath(); ctx.arc(p.x, p.y, r * 1.9, 0, Math.PI * 2); ctx.fill();
            ctx.fillStyle = `rgba(255,242,192,${tw})`;
            ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, Math.PI * 2); ctx.fill();
          } else if (item.type === "ornament") {
            const { p, orn } = item, r = Math.max(2.2, orn.radius * p.scale);
            const [cr, cg, cb] = orn.color;
            const grad = ctx.createRadialGradient(p.x - r * 0.3, p.y - r * 0.3, r * 0.1, p.x, p.y, r);
            grad.addColorStop(0, "#fff"); grad.addColorStop(0.45, `rgb(${cr},${cg},${cb})`); grad.addColorStop(1, `rgba(${cr},${cg},${cb},0.2)`);
            ctx.fillStyle = grad; ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, Math.PI * 2); ctx.fill();
          } else if (item.type === "gift") {
            drawGift(item.g, item.p);
          } else if (item.type === "star") {
            drawTopStar(item.p, t);
          } else if (item.type === "photo") {
            drawPhotoCard(item.node, item.p, item.isFocused);
          }
        }

        ctx.fillStyle = "rgba(255,255,255,0.85)";
        for (const f of snowFlakes) {
          f.x += f.vx * dt + Math.sin(t + f.y * 0.01) * 6 * dt;
          f.y += f.vy * dt;
          if (f.y > H + 8) { f.y = -8; f.x = Math.random() * W; }
          if (f.x < -8) f.x = W + 8; if (f.x > W + 8) f.x = -8;
          ctx.globalAlpha = f.alpha;
          ctx.beginPath(); ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2); ctx.fill();
        }
        ctx.globalAlpha = 1;

        // 实时手势黄色发光光标（捏合时高亮）
        if (handCursor.active) {
          ctx.save();
          const r = handCursor.pinch ? 14 : 9;
          ctx.fillStyle = handCursor.pinch ? "rgba(255, 224, 96, 0.94)" : "rgba(130, 245, 218, 0.82)";
          ctx.shadowColor = handCursor.pinch ? "#ffd94a" : "#7bf0d2";
          ctx.shadowBlur = 20;
          ctx.beginPath(); ctx.arc(handCursor.x, handCursor.y, r, 0, Math.PI * 2); ctx.fill();
          ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 2; ctx.stroke();
          ctx.restore();
        }

        requestAnimationFrame(animate);
      }

      // 鼠标/触控兜底交互（手机：单指拖动旋转，双指捏合散开/聚合）
      const activePointers = new Map();
      let lastPinchDist = 0;
      canvas.addEventListener("pointerdown", (e) => {
        try { canvas.setPointerCapture(e.pointerId); } catch (_) {}
        activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
        if (activePointers.size === 2) { const pts = [...activePointers.values()]; lastPinchDist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y); isDragging = false; return; }
        isDragging = true; lastPtrX = ptrDownX = e.clientX; lastPtrY = ptrDownY = e.clientY;
      });
      window.addEventListener("pointermove", (e) => {
        if (activePointers.has(e.pointerId)) activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
        if (activePointers.size === 2) { const pts = [...activePointers.values()]; const d = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y); if (lastPinchDist > 0) { targetScatter = Math.max(0, Math.min(1, targetScatter + (d - lastPinchDist) * 0.004)); const b2 = document.getElementById("scatterToggleBtn"); b2.textContent = targetScatter > 0.5 ? "❄ 聚合圣诞树" : "✦ 散开星空"; } lastPinchDist = d; return; }
        if (!isDragging) return;
        targetRotY += (e.clientX - lastPtrX) * 0.0085;
        targetPitch = Math.max(-0.42, Math.min(0.55, targetPitch + (e.clientY - lastPtrY) * 0.005));
        lastPtrX = e.clientX; lastPtrY = e.clientY;
      });
      function endPointer(e) {
        const wasPinch = activePointers.size === 2;
        activePointers.delete(e.pointerId);
        if (activePointers.size < 2) lastPinchDist = 0;
        if (wasPinch) { isDragging = false; return; }
        if (!isDragging) return;
        isDragging = false;
        if (Math.hypot(e.clientX - ptrDownX, e.clientY - ptrDownY) < 8) handleCanvasClick(e.clientX, e.clientY);
      }
      window.addEventListener("pointerup", endPointer);
      window.addEventListener("pointercancel", endPointer);

      function handleCanvasClick(cx, cy) {
        if (focusedPhotoIdx !== -1) {
          focusedPhotoIdx = -1;
          setModeStatus(targetScatter > 0.5 ? "散开星空" : "聚合圣诞树");
          return;
        }
        let hit = -1, bestDist = Infinity;
        photoNodes.forEach((n, i) => {
          const d = Math.hypot(cx - n.screenX, cy - n.screenY);
          if (d < Math.max(36, n.screenSize * 0.58) && d < bestDist) { bestDist = d; hit = i; }
        });
        if (hit !== -1) {
          focusedPhotoIdx = hit;
          setModeStatus("正在查看回忆照片 · 点击任意处返回");
        }
      }

      function setScatterState(val, reason) {
        targetScatter = val ? 1 : 0;
        if (!val) focusedPhotoIdx = -1;
        const btn = document.getElementById("scatterToggleBtn");
        btn.textContent = val ? "❄ 聚合圣诞树" : "✦ 散开星空";
        btn.classList.toggle("active", !!val);
        if (reason) setModeStatus(reason, gestureEnabled);
      }

      // 统一手势动作触发（带防抖）
      function applyStableGesture(gType, cursorX, cursorY) {
        if (gType === pendingGesture) {
          pendingCount++;
        } else {
          pendingGesture = gType;
          pendingCount = 1;
        }
        if (pendingCount < 4 || gType === confirmedGesture) return;
        confirmedGesture = gType;

        const badge = document.getElementById("gestureLiveBadge");
        if (gType === "OPEN") {
          focusedPhotoIdx = -1;
          setScatterState(true, "✋ 手势：张开五指 · 粒子散开星空");
          badge.textContent = "✋ 已识别：张开散开";
          badge.classList.add("active");
        } else if (gType === "FIST") {
          focusedPhotoIdx = -1;
          setScatterState(false, "✊ 手势：握拳 · 聚合 3D 圣诞树");
          badge.textContent = "✊ 已识别：握拳聚合";
          badge.classList.add("active");
        } else if (gType === "PINCH") {
          let best = 0, bestD = Infinity;
          photoNodes.forEach((n, i) => {
            const d = Math.hypot(cursorX - n.screenX, cursorY - n.screenY);
            if (d < bestD) { bestD = d; best = i; }
          });
          focusedPhotoIdx = best;
          setModeStatus("👌 手势：捏合 · 放大回忆照片", true);
          badge.textContent = "👌 已识别：捏合看图";
          badge.classList.add("active");
        }
      }

      // ======================== 双引擎自动手势识别 ========================
      function loadScriptWithTimeout(src, ms = 4200) {
        return new Promise((resolve, reject) => {
          if (document.querySelector(`script[src="${src}"]`)) return resolve();
          const s = document.createElement("script");
          const timer = setTimeout(() => { s.remove(); reject(new Error("timeout")); }, ms);
          s.src = src;
          s.crossOrigin = "anonymous";
          s.onload = () => { clearTimeout(timer); resolve(); };
          s.onerror = () => { clearTimeout(timer); s.remove(); reject(new Error("error")); };
          document.head.appendChild(s);
        });
      }

      async function loadMediaPipeHands() {
        const mirrors = [
          "https://cdn.jsdelivr.net/npm/@mediapipe/hands/",
          "https://fastly.jsdelivr.net/npm/@mediapipe/hands/",
          "https://unpkg.com/@mediapipe/hands/"
        ];
        // 手机优化 v2：三个镜像并行抢 2.5 秒，谁先成就用谁，不再一个一个等 12 秒
        const attempts = mirrors.map(async (base) => { await loadScriptWithTimeout(base + "hands.js", 2500); if (window.Hands) return base; throw new Error("no Hands"); });
        try { return await Promise.any(attempts); } catch (_) { return null; }
      }

      function classifyMediaPipeHand(lm) {
        const tipIds = [8, 12, 16, 20], pipIds = [6, 10, 14, 18];
        let extended = 0;
        for (let i = 0; i < 4; i++) {
          if (lm[tipIds[i]].y < lm[pipIds[i]].y - 0.02) extended++;
        }
        const pinchDist = Math.hypot(lm[4].x - lm[8].x, lm[4].y - lm[8].y);
        if (pinchDist < 0.058) return "PINCH";
        if (extended >= 4) return "OPEN";
        if (extended <= 1) return "FIST";
        return "MOVE";
      }

      // 离线纯本地视觉手势引擎（不依赖外网 CDN：基于肤色/运动质心与手部面积比识别）
      function startLocalVisionFallback(video) {
        gestureEngine = "local_cv";
        const work = document.createElement("canvas");
        work.width = 96; work.height = 72;
        const wctx = work.getContext("2d", { willReadFrequently: true });
        let prevFrame = null;
        let smoothX = 0.5, smoothY = 0.5;

        setModeStatus("✋ 离线手势引擎已就绪：挥手旋转 · 贴近张开散开 · 远离/收拳聚合", true);
        showToast("已切换为离线零依赖手势引擎 ✨");

        function loop() {
          if (!gestureEnabled || gestureEngine !== "local_cv") return;
          if (video.readyState >= 2) {
            wctx.save();
            wctx.scale(-1, 1);
            wctx.drawImage(video, -96, 0, 96, 72);
            wctx.restore();

            if (showPreview) {
              pctx.save();
              pctx.scale(-1, 1);
              pctx.drawImage(video, -156, 0, 156, 117);
              pctx.restore();
            }

            const img = wctx.getImageData(0, 0, 96, 72).data;
            let motionCount = 0, sumX = 0, sumY = 0, skinCount = 0;

            if (prevFrame) {
              for (let y = 0; y < 72; y += 2) {
                for (let x = 0; x < 96; x += 2) {
                  const idx = (y * 96 + x) * 4;
                  const r = img[idx], g = img[idx + 1], b = img[idx + 2];
                  const diff = Math.abs(r - prevFrame[idx]) + Math.abs(g - prevFrame[idx + 1]) + Math.abs(b - prevFrame[idx + 2]);
                  const isSkin = r > 95 && g > 40 && b > 20 && r > g && r > b && Math.abs(r - g) > 15;
                  if (isSkin) skinCount++;
                  if (diff > 48) {
                    motionCount++;
                    sumX += x;
                    sumY += y;
                  }
                }
              }
            }
            prevFrame = new Uint8ClampedArray(img);

            const totalSampled = (96 / 2) * (72 / 2);
            const skinRatio = skinCount / totalSampled;

            if (motionCount > 18) {
              const cx = (sumX / motionCount) / 96;
              const cy = (sumY / motionCount) / 72;
              smoothX = lerp(smoothX, cx, 0.35);
              smoothY = lerp(smoothY, cy, 0.35);
              handCursor.active = true;
              handCursor.x = smoothX * W;
              handCursor.y = smoothY * H;
              handCursor.pinch = false;
              targetRotY += (smoothX - 0.5) * 0.11;

              if (skinRatio > 0.24) {
                applyStableGesture("OPEN", handCursor.x, handCursor.y);
              } else if (skinRatio > 0.05 && skinRatio < 0.14) {
                applyStableGesture("FIST", handCursor.x, handCursor.y);
              }
            } else {
              handCursor.active = false;
            }
          }
          requestAnimationFrame(loop);
        }
        requestAnimationFrame(loop);
      }

      async function startGestureControl(isAutoAttempt = false) {
        if (gestureEnabled) return;
        const btn = document.getElementById("gestureBtn");
        const banner = document.getElementById("gestureBanner");

        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
          setModeStatus("当前环境不支持摄像头 · 手指拖动 / 点下面按钮一样能玩");
          return;
        }

        try {
          const video = document.getElementById("camVideo");
          gestureStream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: "user", width: { ideal: 320 }, height: { ideal: 240 } },
            audio: false
          });
          video.srcObject = gestureStream;
          await video.play();

          banner.classList.remove("show");
          gestureEnabled = true;
          btn.classList.add("active");
          setModeStatus("✋ 摄像头已开启，正在加载高精度 21 点手势识别…", true);

          // 优先加载 MediaPipe Hands，多镜像失败则自动回退本地视觉引擎
          const mirrorBase = await loadMediaPipeHands();
          if (!gestureEnabled) return;

          if (mirrorBase && window.Hands) {
            gestureEngine = "mediapipe";
            const hands = new window.Hands({
              locateFile: (file) => mirrorBase + file
            });
            hands.setOptions({
              maxNumHands: 1,
              modelComplexity: 0,
              minDetectionConfidence: 0.65,
              minTrackingConfidence: 0.6
            });

            hands.onResults((res) => {
              if (!gestureEnabled || gestureEngine !== "mediapipe") return;

              if (showPreview) {
                pctx.save();
                pctx.scale(-1, 1);
                pctx.drawImage(video, -156, 0, 156, 117);
                pctx.restore();
              }

              const lm = res.multiHandLandmarks && res.multiHandLandmarks[0];
              if (!lm) {
                handCursor.active = false;
                return;
              }

              // 在迷你校准窗绘制手部关键点
              if (showPreview) {
                pctx.fillStyle = "#7bf0d2";
                for (const pt of lm) {
                  pctx.beginPath();
                  pctx.arc((1 - pt.x) * 156, pt.y * 117, 2.2, 0, Math.PI * 2);
                  pctx.fill();
                }
              }

              const ix = (1 - lm[8].x) * W;
              const iy = lm[8].y * H;
              handCursor.active = true;
              handCursor.x = ix;
              handCursor.y = iy;

              const palmX = 1 - lm[9].x;
              const palmY = lm[9].y;
              targetRotY += (palmX - 0.5) * 0.085;
              targetPitch = lerp(targetPitch, (palmY - 0.5) * 0.55, 0.12);

              const gType = classifyMediaPipeHand(lm);
              handCursor.pinch = gType === "PINCH";
              if (gType === "OPEN" || gType === "FIST" || gType === "PINCH") {
                applyStableGesture(gType, ix, iy);
              }
            });

            setModeStatus("✋ 手势控制已就绪：张开散开 · 握拳聚合 · 捏合放大照片", true);
            showToast("手势控制已就绪！对着镜头伸手试试 ✨");

            async function pump() {
              if (!gestureEnabled || gestureEngine !== "mediapipe") return;
              if (video.readyState >= 2) {
                try { await hands.send({ image: video }); } catch (_) {}
              }
              requestAnimationFrame(pump);
            }
            requestAnimationFrame(pump);
          } else {
            startLocalVisionFallback(video);
          }
        } catch (err) {
          // 若自动尝试被浏览器安全策略拦截或用户暂未授权，显示一键横幅
          if (isAutoAttempt) {
            banner.classList.add("show");
            setModeStatus("点顶部「授权摄像头」即可开启手势 · 现已支持鼠标/触控交互");
          } else {
            showToast("未获取到摄像头权限（需在 localhost 或 HTTPS 下允许摄像头）");
            setModeStatus("未授权摄像头 · 可直接拖拽旋转 / 点击照片放大");
          }
        }
      }

      function stopGestureControl() {
        gestureEnabled = false;
        gestureEngine = "none";
        handCursor.active = false;
        confirmedGesture = "";
        document.getElementById("gestureBtn").classList.remove("active");
        if (gestureStream) {
          gestureStream.getTracks().forEach((tr) => tr.stop());
          gestureStream = null;
        }
        setModeStatus("已暂停手势控制 · 点右侧 ✋ 可随时重新开启", false);
        showToast("已关闭手势控制");
      }

      document.getElementById("gestureBtn").addEventListener("click", () => {
        if (gestureEnabled) stopGestureControl();
        else startGestureControl(false);
      });
      document.getElementById("gestureBanner").addEventListener("click", () => {
        startGestureControl(false);
      });
      document.getElementById("togglePreviewBtn").addEventListener("click", () => {
        showPreview = !showPreview;
        document.getElementById("camPreviewWrap").classList.toggle("open", showPreview);
        document.getElementById("togglePreviewBtn").classList.toggle("active", showPreview);
      });

      // 其他按钮绑定
      document.getElementById("scatterToggleBtn").addEventListener("click", () => {
        setScatterState(targetScatter < 0.5, targetScatter < 0.5 ? "散开星空 · 点击照片可放大" : "聚合圣诞树");
      });
      document.getElementById("replayBtn").addEventListener("click", () => {
        focusedPhotoIdx = -1; scatter = 1; targetScatter = 0; targetRotY += Math.PI * 0.8;
        setScatterState(false, "重播聚合 · 星光归位");
      });
      document.getElementById("zenBtn").addEventListener("click", () => {
        const isZen = document.body.classList.toggle("zen-mode");
        document.getElementById("zenBtn").textContent = isZen ? "✧ 显示界面" : "✧ 净化背景";
      });
      document.getElementById("fsBtn").addEventListener("click", () => {
        if (!document.fullscreenElement) document.documentElement.requestFullscreen?.().catch(() => {});
        else document.exitFullscreen?.().catch(() => {});
      });

      // 合成八音盒音乐
      let audioCtx = null, musicPlaying = false, musicTimer = null, noteIdx = 0;
      const melody = [
        [330,0.35],[330,0.35],[330,0.7],[330,0.35],[330,0.35],[330,0.7],
        [330,0.35],[392,0.35],[262,0.45],[294,0.25],[330,1.0],
        [349,0.35],[349,0.35],[349,0.45],[349,0.25],[349,0.35],[330,0.35],
        [330,0.35],[330,0.35],[330,0.35],[294,0.35],[294,0.35],[330,0.35],[294,0.7],[392,0.7]
      ];
      function playChime(freq, dur) {
        if (!audioCtx) return;
        const osc = audioCtx.createOscillator(), gain = audioCtx.createGain();
        osc.type = "sine"; osc.frequency.value = freq * 2;
        const now = audioCtx.currentTime;
        gain.gain.setValueAtTime(0.001, now);
        gain.gain.exponentialRampToValueAtTime(0.075, now + 0.03);
        gain.gain.exponentialRampToValueAtTime(0.0008, now + dur * 1.4);
        osc.connect(gain); gain.connect(audioCtx.destination);
        osc.start(now); osc.stop(now + dur * 1.5);
      }
      function scheduleNextNote() {
        if (!musicPlaying) return;
        const [f, d] = melody[noteIdx++ % melody.length];
        playChime(f, d);
        musicTimer = setTimeout(scheduleNextNote, d * 900);
      }
      document.getElementById("musicBtn").addEventListener("click", () => {
        musicPlaying = !musicPlaying;
        const btn = document.getElementById("musicBtn");
        btn.classList.toggle("active", musicPlaying);
        btn.textContent = musicPlaying ? "♪ 播放中" : "♪ 音乐";
        if (musicPlaying) {
          audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
          audioCtx.resume?.();
          scheduleNextNote();
        } else {
          clearTimeout(musicTimer);
        }
      });

      // 回忆画廊照片上传
      function renderGalleryGrid() {
        const grid = document.getElementById("galleryGrid");
        grid.innerHTML = "";
        photos.forEach((p, idx) => {
          const item = document.createElement("div");
          item.className = "thumb-item";
          item.innerHTML = `<img src="${p.src}" alt="" /><div class="thumb-cap">${p.caption || "美好回忆"}</div><button class="thumb-del" title="移除">×</button>`;
          item.querySelector(".thumb-del").addEventListener("click", () => {
            if (photos.length <= 1) { showToast("至少保留 1 张照片挂在树上哦"); return; }
            photos.splice(idx, 1);
            if (focusedPhotoIdx >= photos.length) focusedPhotoIdx = -1;
            rebuildPhotoNodes(); renderGalleryGrid();
          });
          grid.appendChild(item);
        });
      }
      function handleFiles(fileList) {
        const files = Array.from(fileList || []).filter((f) => f.type.startsWith("image/"));
        if (!files.length) return;
        let loaded = 0;
        files.forEach((file) => {
          const reader = new FileReader();
          reader.onload = (ev) => {
            const img = new Image(); img.src = ev.target.result;
            photos.unshift({ img, src: ev.target.result, caption: file.name.replace(/\.[^.]+$/, "").slice(0, 12) });
            if (++loaded === files.length) {
              rebuildPhotoNodes(); renderGalleryGrid();
              showToast(`已将 ${loaded} 张照片挂上圣诞树 ✨`);
            }
          };
          reader.readAsDataURL(file);
        });
      }
      document.getElementById("galleryBtn").addEventListener("click", () => { renderGalleryGrid(); document.getElementById("galleryModal").classList.add("open"); });
      document.getElementById("uploadZone").addEventListener("click", () => document.getElementById("photoInput").click());
      document.getElementById("photoInput").addEventListener("change", (e) => { handleFiles(e.target.files); e.target.value = ""; });
      const uploadZone = document.getElementById("uploadZone");
      uploadZone.addEventListener("dragover", (e) => e.preventDefault());
      uploadZone.addEventListener("drop", (e) => { e.preventDefault(); handleFiles(e.dataTransfer.files); });

      // 定制祝福与分享
      document.getElementById("editGreetingBtn").addEventListener("click", () => document.getElementById("greetingModal").classList.add("open"));
      document.getElementById("saveGreetingBtn").addEventListener("click", () => {
        const to = document.getElementById("recipientInput").value;
        const msg = document.getElementById("messageInput").value;
        applyGreetingText(to, msg);
        const params = new URLSearchParams();
        if (to.trim()) params.set("to", to.trim());
        if (msg.trim()) params.set("msg", msg.trim());
        window.location.hash = params.toString();
        document.getElementById("greetingModal").classList.remove("open");
        showToast("专属祝福已更新 ✨");
      });
      document.getElementById("shareBtn").addEventListener("click", async () => {
        try { await navigator.clipboard.writeText(window.location.href); showToast("已复制当前专属链接 🎄"); }
        catch (_) { showToast("请复制浏览器地址栏链接分享给朋友 🎄"); }
      });
      document.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", () => document.getElementById(b.dataset.close).classList.remove("open")));
      document.querySelectorAll(".modal-backdrop").forEach((m) => m.addEventListener("click", (e) => { if (e.target === m) m.classList.remove("open"); }));

      function resize() {
        W = window.innerWidth; H = window.innerHeight;
        DPR = Math.min(window.devicePixelRatio || 1, 2);
        canvas.width = Math.floor(W * DPR); canvas.height = Math.floor(H * DPR);
        ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
        bgOffscreen = buildBackdrop();
        initSkyAndSnow();
      }

      window.addEventListener("resize", resize);
      if (window.visualViewport) window.visualViewport.addEventListener("resize", resize);
      initSceneObjects();
      loadGreetingFromHash();
      resize();
      requestAnimationFrame(animate);

      // 手机优化 v2：手机不自动要摄像头（会被拦截、微信里根本没有），等用户点手势按钮再开；桌面才自动开
      if (isWeChat) { document.getElementById("wechatTip").classList.add("show"); setModeStatus("微信里摄像头不可用 · 手指拖动 / 点下面按钮一样能玩"); }
      else if (!cameraSupported) { setModeStatus("当前环境不支持摄像头 · 手指拖动 / 点下面按钮一样能玩"); }
      else if (isMobile) { setModeStatus("点右下角 ✋ 或顶部横幅，授权摄像头开启手势 · 不授权也能拖动玩"); document.getElementById("gestureBanner").classList.add("show"); }
      else { setTimeout(() => startGestureControl(true), 500); }
      // 手机触控按钮：散开 / 聚合 / 转一圈 / 照片
      document.getElementById("mScatterBtn").addEventListener("click", () => setScatterState(true, "散开星空 · 点击照片可放大"));
      document.getElementById("mGatherBtn").addEventListener("click", () => setScatterState(false, "聚合圣诞树"));
      document.getElementById("mSpinBtn").addEventListener("click", () => { targetRotY += Math.PI * 2; });
      document.getElementById("mGalleryBtn").addEventListener("click", () => { renderGalleryGrid(); document.getElementById("galleryModal").classList.add("open"); });
    })();
  </script>
</body>
</html>
"""


def get_lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


class TreeHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            payload = HTML_TEMPLATE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        else:
            self.send_error(404, "Not Found")

    def log_message(self, format: str, *args: object) -> None:
        return


def export_html(output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(HTML_TEMPLATE, encoding="utf-8")
    print(f"已导出自动手势版独立网页: {output_path.resolve()}")
    print("提示：将 index.html 拖入 https://app.netlify.com/drop 即可获得点开自动启用手势的 HTTPS 公开链接。")


def serve(host: str, port: int, open_browser: bool) -> None:
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer((host, port), TreeHandler) as httpd:
        local_url = f"http://127.0.0.1:{port}"
        print("=" * 62)
        print("  🎄 Aurora Noël · 3D 粒子圣诞树（自动手势版）已启动")
        print(f"  本机访问：{local_url} （打开页面即自动请求摄像头手势）")
        if host == "0.0.0.0":
            print(f"  局域网地址：http://{get_lan_ip()}:{port}")
        print("  按 Ctrl+C 停止服务")
        print("=" * 62)
        if open_browser:
            threading.Timer(0.4, lambda: webbrowser.open(local_url)).start()
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n已停止 3D 粒子圣诞树服务，圣诞快乐！")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Aurora Noël 3D 粒子圣诞树（打开即自动启用手势控制）"
    )
    parser.add_argument("--host", default="127.0.0.1", help="监听地址")
    parser.add_argument("--port", type=int, default=8000, help="监听端口（默认 8000）")
    parser.add_argument("--no-browser", action="store_true", help="启动时不自动打开浏览器")
    parser.add_argument("--export", metavar="FILE", help="导出独立 HTML（例如 index.html）")
    args = parser.parse_args()

    if args.export:
        export_html(Path(args.export))
    else:
        serve(args.host, args.port, open_browser=not args.no_browser)


if __name__ == "__main__":
    main()
