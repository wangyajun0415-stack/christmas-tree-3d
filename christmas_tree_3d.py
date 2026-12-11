#!/usr/bin/env python3
"""
Aurora Noël · 3D 粒子圣诞树（v5：高灵敏度极速手势 + 电影级节日挂饰细节）
=======================================================================
v5 重点升级：
  1. 手势控制灵敏度大幅提升：
     - 取消多帧等待，张开/握拳 1 帧即时响应（带 260ms 防抖锁），伸手即散、握拳即合；
     - 4.5 秒模型首帧看门狗，若外网 CDN 受阻秒切高灵敏离线动作引擎（挥手即散、停手 0.55 秒即合）；
     - 放宽 OK 捏合看图角度容错（保持握拳绝对优先不冲突），左右挥手旋转加入微死区平滑加速；
  2. 圣诞树细节全面升级：
     - 新增姜饼人挂件、迷你圣诞袜、香槟金呼吸灯串、上升金色暖光星尘、冰面树影倒影；
     - 拍立得照片顶部增加精致金色挂钩，放大看图时自动压暗周围环境以突出回忆照片。

用法：
  1. 本地运行：python3 christmas_tree_3d.py
  2. 导出单文件网页：python3 christmas_tree_3d.py --export index.html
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
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover" />
  <title>Aurora Noël · 3D 粒子圣诞树</title>
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
    html, body {
      width: 100%;
      height: 100%;
      height: 100dvh;
      overflow: hidden;
      overscroll-behavior: none;
      background: #040914;
      color: #f4f7fb;
      font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
      user-select: none;
      -webkit-user-select: none;
    }
    #scene {
      position: fixed;
      inset: 0;
      width: 100%;
      height: 100%;
      display: block;
      cursor: grab;
      touch-action: none;
    }
    #scene:active { cursor: grabbing; }

    #camVideo {
      position: fixed;
      left: 0;
      top: 0;
      width: 2px;
      height: 2px;
      opacity: 0.001;
      pointer-events: none;
      z-index: -1;
    }

    .svg-ico {
      width: 15px;
      height: 15px;
      stroke: currentColor;
      fill: none;
      stroke-width: 1.8;
      stroke-linecap: round;
      stroke-linejoin: round;
      flex-shrink: 0;
    }
    .dock-btn .svg-ico { width: 18px; height: 18px; }

    .hud-tl {
      position: fixed;
      top: max(18px, env(safe-area-inset-top));
      left: 20px;
      z-index: 20;
      max-width: min(400px, 66vw);
      transition: opacity 0.35s ease;
    }
    .brand-tag {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 11px;
      letter-spacing: 2px;
      text-transform: uppercase;
      color: #8ee8d8;
      margin-bottom: 4px;
    }
    .main-title {
      font-family: Georgia, "Times New Roman", serif;
      font-style: italic;
      font-weight: 500;
      font-size: clamp(24px, 5vw, 44px);
      line-height: 1.08;
      background: linear-gradient(120deg, #fff6dc 0%, #f8d889 48%, #9cf2de 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      margin-bottom: 8px;
    }
    .greeting-line {
      font-size: clamp(12px, 3vw, 15px);
      color: rgba(245, 241, 228, 0.92);
      margin-bottom: 10px;
      text-shadow: 0 1px 10px rgba(0, 0, 0, 0.75);
    }
    .countdown-row { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
    .countdown-pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 6px 11px;
      border-radius: 999px;
      background: rgba(8, 18, 32, 0.66);
      border: 1px solid rgba(152, 230, 214, 0.3);
      backdrop-filter: blur(8px);
      -webkit-backdrop-filter: blur(8px);
      font-size: 11.5px;
      color: #d8f4ee;
      font-variant-numeric: tabular-nums;
    }
    .pill-btn {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 6px 11px;
      border-radius: 999px;
      background: rgba(12, 22, 38, 0.7);
      border: 1px solid rgba(248, 216, 138, 0.38);
      color: #fce4a8;
      font-size: 11.5px;
      cursor: pointer;
      backdrop-filter: blur(8px);
      -webkit-backdrop-filter: blur(8px);
      transition: all 0.2s ease;
    }
    .pill-btn.active {
      background: rgba(32, 118, 98, 0.78);
      border-color: rgba(140, 245, 218, 0.92);
      color: #e6fff9;
      box-shadow: 0 0 14px rgba(96, 232, 200, 0.42);
    }

    .gesture-banner {
      position: fixed;
      bottom: calc(68px + env(safe-area-inset-bottom));
      left: 50%;
      transform: translateX(-50%);
      z-index: 35;
      display: none;
      align-items: center;
      gap: 8px;
      max-width: 92vw;
      padding: 11px 18px;
      border-radius: 999px;
      background: linear-gradient(120deg, rgba(16, 66, 76, 0.95), rgba(26, 44, 76, 0.95));
      border: 1px solid rgba(132, 248, 220, 0.82);
      color: #ecfff9;
      font-size: 13px;
      white-space: nowrap;
      box-shadow: 0 10px 28px rgba(0, 0, 0, 0.55), 0 0 20px rgba(96, 232, 200, 0.35);
      cursor: pointer;
    }
    .gesture-banner.show { display: inline-flex; }

    .hud-tr {
      position: fixed;
      top: max(18px, env(safe-area-inset-top));
      right: 16px;
      z-index: 20;
      display: flex;
      align-items: center;
      gap: 6px;
      transition: opacity 0.35s ease;
    }

    .hud-right-bar {
      position: fixed;
      right: 14px;
      top: 50%;
      transform: translateY(-50%);
      z-index: 20;
      display: flex;
      flex-direction: column;
      gap: 9px;
      transition: opacity 0.35s ease;
    }
    .dock-btn {
      width: 46px;
      height: 46px;
      border-radius: 13px;
      background: rgba(10, 20, 34, 0.68);
      border: 1px solid rgba(180, 224, 220, 0.26);
      color: #f4ebd2;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 2px;
      cursor: pointer;
      backdrop-filter: blur(10px);
      -webkit-backdrop-filter: blur(10px);
    }
    .dock-btn span.lbl { font-size: 9px; opacity: 0.9; }
    .dock-btn.active {
      background: rgba(24, 112, 94, 0.85);
      border-color: rgba(132, 248, 220, 0.95);
      box-shadow: 0 0 16px rgba(104, 240, 208, 0.48);
      color: #ffffff;
    }

    .hud-bl {
      position: fixed;
      left: 14px;
      bottom: max(14px, env(safe-area-inset-bottom));
      z-index: 20;
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 6px;
      max-width: calc(100vw - 132px);
    }
    .status-dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: #7bf0d2;
      box-shadow: 0 0 8px #7bf0d2;
      flex-shrink: 0;
    }
    .status-dot.live { background: #4ade80; box-shadow: 0 0 10px #4ade80; }

    .hud-br {
      position: fixed;
      right: 14px;
      bottom: max(14px, env(safe-area-inset-bottom));
      z-index: 20;
      display: flex;
      flex-direction: column;
      align-items: flex-end;
      gap: 6px;
      transition: opacity 0.35s ease;
    }
    .cam-preview-wrap {
      display: none;
      width: 144px;
      height: 108px;
      border-radius: 12px;
      overflow: hidden;
      border: 1.5px solid rgba(140, 245, 218, 0.65);
      background: rgba(4, 10, 20, 0.92);
      box-shadow: 0 10px 28px rgba(0, 0, 0, 0.6);
      position: relative;
    }
    .cam-preview-wrap.open { display: block; }
    #camPreviewCanvas { width: 100%; height: 100%; display: block; }
    .cam-tag {
      position: absolute;
      left: 5px;
      right: 5px;
      bottom: 5px;
      font-size: 9.5px;
      padding: 2px 6px;
      border-radius: 6px;
      background: rgba(4, 12, 22, 0.84);
      color: #8ee8d8;
      text-align: center;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      pointer-events: none;
    }
    .gesture-pills { display: flex; align-items: center; gap: 6px; }
    .gesture-chip {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      font-size: 11px;
      color: rgba(220, 242, 238, 0.92);
      background: rgba(8, 18, 32, 0.72);
      border: 1px solid rgba(152, 230, 214, 0.3);
      padding: 6px 10px;
      border-radius: 999px;
      cursor: pointer;
    }
    .gesture-chip.active {
      border-color: #ffd966;
      color: #ffe89e;
      background: rgba(58, 46, 16, 0.82);
    }

    body.zen-mode .hud-tl,
    body.zen-mode .hud-tr,
    body.zen-mode .hud-right-bar,
    body.zen-mode .hud-br {
      opacity: 0;
      pointer-events: none;
    }

    .modal-backdrop {
      position: fixed; inset: 0; z-index: 50;
      background: rgba(3, 8, 18, 0.76);
      backdrop-filter: blur(8px); -webkit-backdrop-filter: blur(8px);
      display: none; align-items: center; justify-content: center; padding: 16px;
    }
    .modal-backdrop.open { display: flex; }
    .modal-card {
      width: min(540px, 94vw); max-height: 82dvh; overflow-y: auto;
      background: linear-gradient(160deg, rgba(12, 24, 40, 0.97), rgba(7, 14, 26, 0.98));
      border: 1px solid rgba(164, 232, 216, 0.34);
      border-radius: 18px; padding: 20px;
    }
    .modal-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; }
    .modal-title { font-size: 16px; font-weight: 600; color: #fce4a8; }
    .close-btn {
      width: 30px; height: 30px; border-radius: 50%;
      border: 1px solid rgba(255, 255, 255, 0.2);
      background: rgba(255, 255, 255, 0.08);
      color: #fff; cursor: pointer; font-size: 16px;
    }
    .upload-zone {
      border: 1.5px dashed rgba(154, 232, 214, 0.48);
      border-radius: 14px; padding: 16px; text-align: center;
      background: rgba(20, 44, 58, 0.28); cursor: pointer; margin-bottom: 14px;
    }
    .upload-zone p { font-size: 13px; color: #d6f2ec; margin-top: 6px; }
    .upload-zone small { font-size: 11px; color: rgba(210, 228, 232, 0.7); }
    .gallery-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(92px, 1fr)); gap: 10px; }
    .thumb-item { position: relative; border-radius: 10px; overflow: hidden; background: #fff; padding: 5px 5px 16px 5px; }
    .thumb-item img { width: 100%; aspect-ratio: 1 / 1; object-fit: cover; border-radius: 5px; display: block; }
    .thumb-cap { font-size: 10px; color: #334155; text-align: center; margin-top: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .thumb-del {
      position: absolute; top: 6px; right: 6px; width: 20px; height: 20px;
      border-radius: 50%; border: none; background: rgba(12, 18, 28, 0.8); color: #fff; font-size: 12px; cursor: pointer;
    }
    .field-group { margin-bottom: 12px; }
    .field-group label { display: block; font-size: 12px; color: #a6ded2; margin-bottom: 5px; }
    .field-group input {
      width: 100%; padding: 10px 12px; border-radius: 10px;
      border: 1px solid rgba(164, 232, 216, 0.3);
      background: rgba(6, 14, 24, 0.8); color: #fff; font-size: 14px; outline: none;
    }
    .primary-btn {
      width: 100%; padding: 11px 14px; border-radius: 10px; border: none;
      background: linear-gradient(120deg, #e8bf68, #7be0c8);
      color: #08131f; font-weight: 600; font-size: 14px; cursor: pointer; margin-top: 6px;
    }
    .toast {
      position: fixed; top: max(68px, env(safe-area-inset-top)); left: 50%;
      transform: translateX(-50%) translateY(-10px); z-index: 60;
      padding: 9px 16px; border-radius: 999px; max-width: 88vw; text-align: center;
      background: rgba(12, 26, 42, 0.94); border: 1px solid rgba(248, 216, 138, 0.58);
      color: #fce4a8; font-size: 12.5px; opacity: 0; pointer-events: none;
      transition: all 0.25s ease;
    }
    .toast.show { opacity: 1; transform: translateX(-50%) translateY(0); }

    @media (max-width: 640px) {
      .hud-tl { left: 12px; max-width: 60vw; }
      .hud-tr { right: 10px; flex-direction: column; align-items: flex-end; gap: 6px; }
      .hud-right-bar { right: 10px; top: 53%; gap: 8px; }
      .dock-btn { width: 42px; height: 42px; border-radius: 11px; }
      .hud-bl { left: 10px; max-width: calc(100vw - 122px); }
      .hud-br { right: 10px; }
      #gestureLiveBadge { display: none; }
      .cam-preview-wrap { width: 112px; height: 84px; }
      .gesture-banner { font-size: 12px; padding: 10px 14px; }
    }
  </style>
</head>
<body>
  <canvas id="scene"></canvas>
  <video id="camVideo" playsinline webkit-playsinline="true" autoplay muted></video>

  <div class="gesture-banner" id="gestureBanner">
    <svg class="svg-ico" viewBox="0 0 24 24"><path d="M18 11V6a2 2 0 0 0-4 0v4"/><path d="M14 10V4a2 2 0 0 0-4 0v6"/><path d="M10 10.5V6a2 2 0 0 0-4 0v8"/><path d="M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-5.99-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15"/></svg>
    <span id="gestureBannerText">点此开启摄像头手势控制</span>
  </div>

  <div class="hud-tl">
    <div class="brand-tag">
      <svg class="svg-ico" viewBox="0 0 24 24"><path d="M12 2v20M2 12h20M4.93 4.93l14.14 14.14M19.07 4.93L4.93 19.07"/></svg>
      <span>Aurora Noël</span>
    </div>
    <h1 class="main-title">Merry Christmas</h1>
    <div class="greeting-line" id="greetingText">愿今夜的星光，落满你身旁。</div>
    <div class="countdown-row">
      <div class="countdown-pill" id="countdownText">倒计时计算中…</div>
      <button class="pill-btn" id="editGreetingBtn">
        <svg class="svg-ico" viewBox="0 0 24 24"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>
        <span>定制祝福</span>
      </button>
    </div>
  </div>

  <div class="hud-tr">
    <button class="pill-btn" id="scatterToggleBtn">
      <svg class="svg-ico" viewBox="0 0 24 24"><path d="M12 3l2.2 5.8L20 11l-5.8 2.2L12 19l-2.2-5.8L4 11l5.8-2.2z"/></svg>
      <span id="scatterBtnLabel">散开星空</span>
    </button>
    <button class="pill-btn" id="musicBtn">
      <svg class="svg-ico" viewBox="0 0 24 24"><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg>
      <span id="musicBtnLabel">音乐</span>
    </button>
    <button class="pill-btn" id="fsBtn" title="全屏">
      <svg class="svg-ico" viewBox="0 0 24 24"><path d="M8 3H5a2 2 0 0 0-2 2v3m18 0V5a2 2 0 0 0-2-2h-3m0 18h3a2 2 0 0 0 2-2v-3M3 16v3a2 2 0 0 0 2 2h3"/></svg>
    </button>
  </div>

  <div class="hud-right-bar">
    <button class="dock-btn" id="replayBtn" title="重播聚合">
      <svg class="svg-ico" viewBox="0 0 24 24"><path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/></svg>
      <span class="lbl">重播</span>
    </button>
    <button class="dock-btn" id="galleryBtn" title="上传照片">
      <svg class="svg-ico" viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="m21 15-5-5L5 21"/></svg>
      <span class="lbl">画廊</span>
    </button>
    <button class="dock-btn" id="gestureBtn" title="手势控制">
      <svg class="svg-ico" viewBox="0 0 24 24"><path d="M18 11V6a2 2 0 0 0-4 0v4"/><path d="M14 10V4a2 2 0 0 0-4 0v6"/><path d="M10 10.5V6a2 2 0 0 0-4 0v8"/><path d="M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-5.99-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15"/></svg>
      <span class="lbl">手势</span>
    </button>
    <button class="dock-btn" id="shareBtn" title="分享链接">
      <svg class="svg-ico" viewBox="0 0 24 24"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.59 13.51 6.83 3.98M15.41 6.51l-6.82 3.98"/></svg>
      <span class="lbl">分享</span>
    </button>
  </div>

  <div class="hud-bl">
    <div class="countdown-pill" id="modeStatusPill">
      <span class="status-dot" id="statusDot"></span>
      <span id="modeStatusText">点下方按钮开启手势控制</span>
    </div>
    <button class="pill-btn" id="zenBtn">
      <svg class="svg-ico" viewBox="0 0 24 24"><path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>
      <span id="zenBtnLabel">净化背景</span>
    </button>
  </div>

  <div class="hud-br">
    <div class="cam-preview-wrap" id="camPreviewWrap">
      <canvas id="camPreviewCanvas" width="144" height="108"></canvas>
      <div class="cam-tag" id="camTag">镜头待机</div>
    </div>
    <div class="gesture-pills">
      <button class="gesture-chip" id="togglePreviewBtn">
        <svg class="svg-ico" viewBox="0 0 24 24"><path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z"/><circle cx="12" cy="13" r="3"/></svg>
        <span>校准窗</span>
      </button>
      <div class="gesture-chip" id="gestureLiveBadge">张开散开 · 握拳聚合 · OK手势看图</div>
    </div>
  </div>

  <div class="modal-backdrop" id="galleryModal">
    <div class="modal-card">
      <div class="modal-head">
        <div class="modal-title">回忆画廊 · 上传照片挂上圣诞树</div>
        <button class="close-btn" data-close="galleryModal">×</button>
      </div>
      <div class="upload-zone" id="uploadZone">
        <p>点击从相册选择照片（支持多选）</p>
        <small>上传后自动以带金钩的暖光拍立得相框挂上圣诞树</small>
        <input type="file" id="photoInput" accept="image/*" multiple style="display:none;" />
      </div>
      <div class="gallery-grid" id="galleryGrid"></div>
    </div>
  </div>

  <div class="modal-backdrop" id="greetingModal">
    <div class="modal-card" style="max-width: 400px;">
      <div class="modal-head">
        <div class="modal-title">定制你的专属圣诞祝福</div>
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

      const isMobile = /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent);
      const isWeChat = /MicroMessenger/i.test(navigator.userAgent);

      let W = 0, H = 0, DPR = Math.min(window.devicePixelRatio || 1, 2);

      function drawRoundedRect(c, x, y, w, h, r) {
        const radius = Math.max(0, Math.min(r, w / 2, h / 2));
        c.beginPath();
        c.moveTo(x + radius, y);
        c.lineTo(x + w - radius, y);
        c.quadraticCurveTo(x + w, y, x + w, y + radius);
        c.lineTo(x + w, y + h - radius);
        c.quadraticCurveTo(x + w, y + h, x + w - radius, y + h);
        c.lineTo(x + radius, y + h);
        c.quadraticCurveTo(x, y + h, x, y + h - radius);
        c.lineTo(x, y + radius);
        c.quadraticCurveTo(x, y, x + radius, y);
        c.closePath();
      }

      let rotY = 0.25, targetRotY = 0.25;
      let pitch = 0.14, targetPitch = 0.14;
      let scatter = 0, targetScatter = 0;
      let focusedPhotoIdx = -1;
      let focusOverlayAlpha = 0;
      let isDragging = false, lastPtrX = 0, lastPtrY = 0, ptrDownX = 0, ptrDownY = 0;
      let autoRotate = true;

      let handCursor = { active: false, x: 0, y: 0, pinch: false };
      let gestureEnabled = false;
      let gestureEngine = "none";
      let gestureStream = null;
      let showPreview = false;
      let confirmedGesture = "";
      let lastTriggerTime = 0;
      let watchdogTimer = null;

      let toastTimer = null;
      function showToast(msg, duration = 2600) {
        const el = document.getElementById("toast");
        el.textContent = msg;
        el.classList.add("show");
        clearTimeout(toastTimer);
        toastTimer = setTimeout(() => el.classList.remove("show"), duration);
      }

      function setModeStatus(text, isLive = false) {
        document.getElementById("modeStatusText").textContent = text;
        document.getElementById("statusDot").classList.toggle("live", isLive || gestureEnabled);
      }

      function setPreviewOpen(open) {
        showPreview = open;
        document.getElementById("camPreviewWrap").classList.toggle("open", open);
        document.getElementById("togglePreviewBtn").classList.toggle("active", open);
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
          drawRoundedRect(g, 84, 66, 72, 14, 7); g.fill();
          g.beginPath(); g.arc(158, 66, 8, 0, Math.PI * 2); g.fill();
        } else if (kind === "aurora") {
          const bg = g.createLinearGradient(0, 0, 0, 240);
          bg.addColorStop(0, "#071426"); bg.addColorStop(0.55, "#15575c"); bg.addColorStop(1, "#0d2036");
          g.fillStyle = bg; g.fillRect(0, 0, 240, 240);
          for (let k = 0; k < 3; k++) {
            g.strokeStyle = `rgba(128, 252, 212, ${0.22 - k * 0.05})`;
            g.lineWidth = 22 + k * 14;
            g.beginPath(); g.moveTo(-10, 110); g.bezierCurveTo(70, 50, 150, 140, 250, 70); g.stroke();
          }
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
          g.fillStyle = "#d93b48";
          drawRoundedRect(g, 68, 108, 96, 84, 16); g.fill();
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

      // v5 丰富场景元素：树冠、双螺旋灯带+丝带、彩球、6种立体挂饰、礼物盒、魔法星环、上升暖光星尘、流星
      const treeParticles = [], spiralParticles = [], ribbonParticles = [], ornaments = [], charms = [], gifts = [];
      const baseRingDots = [], risingEmbers = [], skyStars = [], snowFlakes = [], shootingStars = [];
      let photoNodes = [], bgOffscreen = null;

      function rebuildPhotoNodes() {
        const count = Math.max(1, photos.length);
        photoNodes = photos.map((p, i) => {
          const frac = (i + 0.5) / count;
          const y = -110 + frac * 220, treeR = 46 + frac * 116, angle = i * 2.25 + 0.5;
          const sDist = 250 + (i % 3) * 60;
          return {
            photo: p,
            tx: Math.cos(angle) * (treeR + 28), ty: y, tz: Math.sin(angle) * (treeR + 28),
            sx: Math.cos(angle + 0.4) * sDist, sy: (frac - 0.5) * 260, sz: Math.sin(angle + 0.4) * sDist,
            screenX: 0, screenY: 0, screenSize: 0, zoom: 0
          };
        });
      }

      function initSceneObjects() {
        treeParticles.length = 0; spiralParticles.length = 0; ribbonParticles.length = 0;
        ornaments.length = 0; charms.length = 0; gifts.length = 0;
        baseRingDots.length = 0; risingEmbers.length = 0;

        // 1. 树干粒子
        for (let i = 0; i < 105; i++) {
          const y = 138 + Math.random() * 68, r = Math.random() * 17, a = Math.random() * Math.PI * 2;
          treeParticles.push({
            tx: Math.cos(a) * r, ty: y, tz: Math.sin(a) * r,
            sx: Math.cos(a) * r * 1.1, sy: y, sz: Math.sin(a) * r * 1.1,
            size: 2.2 + Math.random() * 1.5, color: [148, 92, 54], phase: Math.random() * 6.28
          });
        }

        // 2. 分层松针树冠粒子（7 层波浪剪影 + 树心暖金微光 + 树梢雪霜）
        const pCount = isMobile ? 900 : 1400;
        for (let i = 0; i < pCount; i++) {
          const h = Math.pow(Math.random(), 0.76);
          const y = -176 + h * 320;
          const tierWave = 1 + 0.19 * Math.sin(h * Math.PI * 14);
          const maxR = (10 + h * 164) * tierWave;
          const rFrac = Math.sqrt(0.20 + 0.80 * Math.random());
          const r = maxR * rFrac;
          const a = Math.random() * Math.PI * 2;
          const sa = a + (Math.random() - 0.5) * 0.9, sr = 185 + Math.random() * 285, sy = (Math.random() - 0.5) * 360;

          let col;
          const rnd = Math.random();
          if (rFrac < 0.40 && rnd < 0.36) col = [255, 214, 130];
          else if (rFrac > 0.90 && rnd < 0.38) col = [238, 252, 246];
          else if (rnd < 0.48) col = [36, 196, 118];
          else if (rnd < 0.82) col = [86, 232, 162];
          else col = [20, 146, 94];

          treeParticles.push({
            tx: Math.cos(a) * r, ty: y, tz: Math.sin(a) * r,
            sx: Math.cos(sa) * sr, sy, sz: Math.sin(sa) * sr,
            size: 1.5 + Math.random() * 2.4, color: col, phase: Math.random() * 6.28
          });
        }

        // 3. 双股金色螺旋暖光灯带 + 香槟呼吸灯珠
        for (let strand = 0; strand < 2; strand++) {
          const offset = strand * Math.PI, steps = isMobile ? 150 : 200;
          for (let i = 0; i < steps; i++) {
            const t = i / steps, y = -170 + t * 314, r = 14 + t * 170, a = t * Math.PI * 10 + offset;
            spiralParticles.push({
              tx: Math.cos(a) * r, ty: y, tz: Math.sin(a) * r,
              sx: Math.cos(a) * r * 1.15, sy: y, sz: Math.sin(a) * r * 1.15,
              size: 1.8 + (i % 4 === 0 ? 1.9 : 0.6), phase: t * 16 + strand,
              isBulb: i % 7 === 0
            });
          }
        }

        // 3b. 绯红金边螺旋丝带（在树身反向缠绕，增加高级节日层次）
        for (let i = 0; i < (isMobile ? 95 : 130); i++) {
          const t = i / (isMobile ? 95 : 130);
          const y = -155 + t * 295;
          const r = 18 + t * 165;
          const a = -t * Math.PI * 7.5 + 1.1;
          ribbonParticles.push({
            tx: Math.cos(a) * r, ty: y, tz: Math.sin(a) * r,
            sx: Math.cos(a) * r * 1.25, sy: y * 1.1, sz: Math.sin(a) * r * 1.25,
            size: 3.1, phase: t * 10
          });
        }

        // 4. 红、金、玫瑰粉金、银白发光彩球
        const ornPalette = [
          [255, 72, 92], [255, 212, 104], [255, 168, 192], [236, 246, 255]
        ];
        for (let i = 0; i < 48; i++) {
          const h = 0.12 + Math.random() * 0.84, y = -172 + h * 312;
          const r = (12 + h * 162) * 1.02, a = Math.random() * Math.PI * 2, sr = 200 + Math.random() * 210;
          ornaments.push({
            tx: Math.cos(a) * r, ty: y, tz: Math.sin(a) * r,
            sx: Math.cos(a + 0.3) * sr, sy: (Math.random() - 0.5) * 300, sz: Math.sin(a + 0.3) * sr,
            radius: 4.5 + Math.random() * 3.5, color: ornPalette[i % ornPalette.length]
          });
        }

        // 5. 6 种立体节日挂饰（30 个）：拐杖糖、金铃铛、红丝绒蝴蝶结、冰晶雪花、姜饼人、迷你圣诞袜
        const charmKinds = ["cane", "bell", "bow", "flake", "ginger", "sock"];
        for (let i = 0; i < 30; i++) {
          const frac = (i + 0.5) / 30;
          const h = 0.15 + frac * 0.79;
          const y = -170 + h * 308;
          const r = (14 + h * 164) * 1.05;
          const a = i * 2.399 + 0.25;
          const sr = 215 + (i % 5) * 44;
          charms.push({
            kind: charmKinds[i % charmKinds.length],
            tx: Math.cos(a) * r, ty: y, tz: Math.sin(a) * r,
            sx: Math.cos(a + 0.5) * sr, sy: (frac - 0.5) * 315, sz: Math.sin(a + 0.5) * sr,
            size: 11.2 + (i % 3) * 2.2,
            tilt: ((i % 2 === 0 ? 1 : -1) * 0.22),
            phase: i * 0.85
          });
        }

        // 6. 树底 3D 礼物盒 + 魔法光环 + 上升暖光星尘
        const giftStyles = [
          { box: "#d63242", ribbon: "#f9d982" }, { box: "#248f5a", ribbon: "#ffe296" },
          { box: "#edf2f7", ribbon: "#d93644" }, { box: "#e2a63b", ribbon: "#fff4d6" },
          { box: "#b8456e", ribbon: "#fde6a8" }
        ];
        for (let i = 0; i < 18; i++) {
          const a = (i / 18) * Math.PI * 2 + (i % 2) * 0.16, r = 70 + (i % 3) * 38;
          const s = 18 + (i % 3) * 5.5, sr = 225 + Math.random() * 185;
          gifts.push({
            tx: Math.cos(a) * r, ty: 186 + (i % 2) * 8, tz: Math.sin(a) * r,
            sx: Math.cos(a) * sr, sy: 110 + (Math.random() - 0.5) * 240, sz: Math.sin(a) * sr,
            size: s, style: giftStyles[i % giftStyles.length]
          });
        }
        for (let i = 0; i < 72; i++) {
          baseRingDots.push({ angle: (i / 72) * Math.PI * 2, r: 160 + (i % 3) * 18, phase: i * 0.35, speed: 0.45 + (i % 3) * 0.15 });
        }
        for (let i = 0; i < 36; i++) {
          const a = Math.random() * Math.PI * 2, r = 40 + Math.random() * 150;
          risingEmbers.push({
            x: Math.cos(a) * r, y: -150 + Math.random() * 350, z: Math.sin(a) * r,
            vy: 22 + Math.random() * 28, phase: Math.random() * 6.28, size: 1.2 + Math.random() * 1.4
          });
        }

        rebuildPhotoNodes();
      }

      function initSkyAndSnow() {
        skyStars.length = 0; snowFlakes.length = 0;
        for (let i = 0; i < (isMobile ? 105 : 160); i++) {
          skyStars.push({ x: Math.random() * W, y: Math.random() * H * 0.72, r: 0.6 + Math.random() * 1.5, phase: Math.random() * 6.28, speed: 1.2 + Math.random() * 2.2 });
        }
        for (let i = 0; i < (isMobile ? 70 : 105); i++) {
          snowFlakes.push({ x: Math.random() * W, y: Math.random() * H, r: 1.0 + Math.random() * 2.3, vx: -8 + Math.random() * 16, vy: 18 + Math.random() * 32, alpha: 0.35 + Math.random() * 0.55 });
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
        const treeCount = Math.max(20, Math.floor(W / 32));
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

      function drawAtmosphere(t, dt) {
        if (bgOffscreen) ctx.drawImage(bgOffscreen, 0, 0, W, H);
        for (const s of skyStars) {
          const a = 0.25 + 0.75 * (0.5 + 0.5 * Math.sin(t * s.speed + s.phase));
          ctx.fillStyle = `rgba(225, 242, 255, ${a * 0.85})`;
          ctx.beginPath(); ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2); ctx.fill();
        }

        if (Math.random() < dt * 0.25 && shootingStars.length < 2) {
          shootingStars.push({
            x: W * (0.15 + Math.random() * 0.65), y: H * (0.06 + Math.random() * 0.22),
            vx: 260 + Math.random() * 140, vy: 90 + Math.random() * 70, life: 1.0
          });
        }
        for (let i = shootingStars.length - 1; i >= 0; i--) {
          const ss = shootingStars[i];
          ss.x += ss.vx * dt; ss.y += ss.vy * dt; ss.life -= dt * 1.15;
          if (ss.life <= 0) { shootingStars.splice(i, 1); continue; }
          const grad = ctx.createLinearGradient(ss.x, ss.y, ss.x - ss.vx * 0.22, ss.y - ss.vy * 0.22);
          grad.addColorStop(0, `rgba(255, 248, 214, ${ss.life})`);
          grad.addColorStop(1, "rgba(140, 245, 220, 0)");
          ctx.strokeStyle = grad; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.moveTo(ss.x, ss.y); ctx.lineTo(ss.x - ss.vx * 0.22, ss.y - ss.vy * 0.22); ctx.stroke();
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
          for (let x = 0; x <= W; x += 32) {
            const wave = Math.sin(x * 0.0042 + t * (0.42 + band * 0.12) + band * 1.9) * 32 + Math.cos(x * 0.0085 - t * 0.28 + band) * 15;
            ctx.lineTo(x, yBase + wave - 55);
          }
          ctx.lineTo(W, yBase + 95); ctx.closePath(); ctx.fill();
        }
        ctx.restore();

        const mx = W * 0.84, my = H * 0.17, mr = Math.min(W, H) * 0.028;
        ctx.save();
        const moonGlow = ctx.createRadialGradient(mx, my, 2, mx, my, mr * 3.8);
        moonGlow.addColorStop(0, "rgba(255,244,206,0.45)"); moonGlow.addColorStop(1, "rgba(255,244,206,0)");
        ctx.fillStyle = moonGlow; ctx.beginPath(); ctx.arc(mx, my, mr * 3.8, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = "#fff3cc"; ctx.beginPath(); ctx.arc(mx, my, mr, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = "#040d1d"; ctx.beginPath(); ctx.arc(mx + mr * 0.36, my - mr * 0.24, mr * 0.88, 0, Math.PI * 2); ctx.fill();
        ctx.restore();

        // 树底冰面暖金光晕 + 绿色微光倒影
        const gx = W * 0.5, gy = H * 0.795;
        const glowW = Math.min(W * 0.5, 360) * (1 - scatter * 0.35);
        ctx.save(); ctx.translate(gx, gy); ctx.scale(1, 0.28);
        const gGlow = ctx.createRadialGradient(0, 0, 8, 0, 0, glowW);
        gGlow.addColorStop(0, "rgba(255,204,104,0.55)");
        gGlow.addColorStop(0.38, "rgba(86,214,158,0.18)");
        gGlow.addColorStop(0.7, "rgba(248,152,62,0.14)");
        gGlow.addColorStop(1, "rgba(248,140,48,0)");
        ctx.fillStyle = gGlow; ctx.beginPath(); ctx.arc(0, 0, glowW, 0, Math.PI * 2); ctx.fill();
        ctx.restore();
      }

      function project3D(x, y, z, scale3D) {
        const cosY = Math.cos(rotY), sinY = Math.sin(rotY);
        const x1 = x * cosY - z * sinY, z1 = x * sinY + z * cosY;
        const cosP = Math.cos(pitch), sinP = Math.sin(pitch);
        const y2 = y * cosP - z1 * sinP, z2 = y * sinP + z1 * cosP;
        const fov = 680, persp = fov / Math.max(120, fov + z2 + 340);
        return { x: W * 0.5 + x1 * persp * scale3D, y: H * 0.53 + y2 * persp * scale3D, z: z2, scale: persp * scale3D };
      }

      function lerp(a, b, t) { return a + (b - a) * t; }

      function drawTopStar(p, t) {
        const R = 25 * p.scale * (0.93 + 0.09 * Math.sin(t * 3.2)), r = R * 0.44;
        ctx.save(); ctx.translate(p.x, p.y);
        const halo = ctx.createRadialGradient(0, 0, 2, 0, 0, R * 3.3);
        halo.addColorStop(0, "rgba(255,250,210,0.96)");
        halo.addColorStop(0.32, "rgba(255,214,102,0.5)");
        halo.addColorStop(1, "rgba(255,192,64,0)");
        ctx.fillStyle = halo; ctx.beginPath(); ctx.arc(0, 0, R * 3.3, 0, Math.PI * 2); ctx.fill();

        ctx.save();
        ctx.rotate(t * 0.45);
        ctx.strokeStyle = "rgba(255, 242, 184, 0.58)";
        ctx.lineWidth = Math.max(1, 1.4 * p.scale);
        for (let i = 0; i < 8; i++) {
          const ang = (i * Math.PI) / 4, len = (i % 2 === 0 ? R * 2.2 : R * 1.4);
          ctx.beginPath(); ctx.moveTo(Math.cos(ang) * R * 0.5, Math.sin(ang) * R * 0.5);
          ctx.lineTo(Math.cos(ang) * len, Math.sin(ang) * len); ctx.stroke();
        }
        ctx.restore();

        ctx.beginPath();
        for (let i = 0; i < 10; i++) {
          const ang = -Math.PI / 2 + (i * Math.PI) / 5, rad = i % 2 === 0 ? R : r;
          const sx = Math.cos(ang) * rad, sy = Math.sin(ang) * rad;
          if (i === 0) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
        }
        ctx.closePath();
        ctx.fillStyle = "#fff3bc";
        ctx.shadowColor = "rgba(255,214,104,0.95)"; ctx.shadowBlur = 18; ctx.fill();
        ctx.restore();
      }

      // 6 种精致立体挂饰：拐杖糖、金铃铛、红丝绒蝴蝶结、冰晶雪花、姜饼人、圣诞袜
      function drawCharm(ch, p, t) {
        const s = ch.size * p.scale;
        if (s < 3.5) return;
        ctx.save();
        ctx.translate(p.x, p.y);
        ctx.rotate(ch.tilt + Math.sin(t * 2.1 + ch.phase) * 0.08);

        if (ch.kind === "cane") {
          ctx.lineCap = "round";
          ctx.strokeStyle = "#ffffff"; ctx.lineWidth = s * 0.34;
          ctx.beginPath(); ctx.moveTo(0, s * 0.72); ctx.lineTo(0, -s * 0.2);
          ctx.arc(s * 0.28, -s * 0.2, s * 0.28, Math.PI, 0, false); ctx.stroke();
          ctx.strokeStyle = "#e63946"; ctx.lineWidth = s * 0.30;
          ctx.setLineDash([s * 0.26, s * 0.24]);
          ctx.beginPath(); ctx.moveTo(0, s * 0.72); ctx.lineTo(0, -s * 0.2);
          ctx.arc(s * 0.28, -s * 0.2, s * 0.28, Math.PI, 0, false); ctx.stroke();
          ctx.setLineDash([]);
        } else if (ch.kind === "bell") {
          const grad = ctx.createLinearGradient(-s * 0.5, -s * 0.5, s * 0.5, s * 0.5);
          grad.addColorStop(0, "#fff4b8"); grad.addColorStop(0.5, "#f4c452"); grad.addColorStop(1, "#b87a1c");
          ctx.fillStyle = grad;
          ctx.beginPath();
          ctx.moveTo(0, -s * 0.55);
          ctx.bezierCurveTo(s * 0.52, -s * 0.45, s * 0.55, s * 0.2, s * 0.68, s * 0.42);
          ctx.lineTo(-s * 0.68, s * 0.42);
          ctx.bezierCurveTo(-s * 0.55, s * 0.2, -s * 0.52, -s * 0.45, 0, -s * 0.55);
          ctx.closePath(); ctx.fill();
          ctx.fillStyle = "#ffe596"; ctx.beginPath(); ctx.arc(0, s * 0.48, s * 0.16, 0, Math.PI * 2); ctx.fill();
          ctx.fillStyle = "#e63946"; ctx.beginPath(); ctx.arc(0, -s * 0.58, s * 0.14, 0, Math.PI * 2); ctx.fill();
        } else if (ch.kind === "bow") {
          ctx.fillStyle = "#e63946"; ctx.strokeStyle = "#ffd980"; ctx.lineWidth = Math.max(0.8, s * 0.07);
          ctx.beginPath(); ctx.moveTo(0, 0); ctx.bezierCurveTo(-s * 0.78, -s * 0.65, -s * 0.92, s * 0.42, 0, s * 0.1); ctx.fill(); ctx.stroke();
          ctx.beginPath(); ctx.moveTo(0, 0); ctx.bezierCurveTo(s * 0.78, -s * 0.65, s * 0.92, s * 0.42, 0, s * 0.1); ctx.fill(); ctx.stroke();
          ctx.lineWidth = s * 0.16; ctx.strokeStyle = "#d62839";
          ctx.beginPath(); ctx.moveTo(-s * 0.1, s * 0.1); ctx.lineTo(-s * 0.42, s * 0.72);
          ctx.moveTo(s * 0.1, s * 0.1); ctx.lineTo(s * 0.42, s * 0.72); ctx.stroke();
          ctx.fillStyle = "#ffe08a"; ctx.beginPath(); ctx.arc(0, 0.04 * s, s * 0.16, 0, Math.PI * 2); ctx.fill();
        } else if (ch.kind === "flake") {
          const glow = 0.72 + 0.28 * Math.sin(t * 3.0 + ch.phase);
          ctx.strokeStyle = `rgba(218, 248, 255, ${glow})`;
          ctx.lineWidth = Math.max(1, s * 0.11); ctx.lineCap = "round";
          for (let i = 0; i < 6; i++) {
            const ang = (i * Math.PI) / 3;
            ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(Math.cos(ang) * s * 0.68, Math.sin(ang) * s * 0.68); ctx.stroke();
          }
          ctx.fillStyle = "#ffffff"; ctx.beginPath(); ctx.arc(0, 0, s * 0.14, 0, Math.PI * 2); ctx.fill();
        } else if (ch.kind === "ginger") {
          // 姜饼人挂件
          ctx.fillStyle = "#c87a3b"; ctx.strokeStyle = "#fff5e4"; ctx.lineWidth = Math.max(0.8, s * 0.06);
          ctx.beginPath(); ctx.arc(0, -s * 0.36, s * 0.28, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
          drawRoundedRect(ctx, -s * 0.24, -s * 0.12, s * 0.48, s * 0.52, s * 0.16); ctx.fill();
          ctx.lineCap = "round"; ctx.strokeStyle = "#c87a3b"; ctx.lineWidth = s * 0.2;
          ctx.beginPath(); ctx.moveTo(-s * 0.46, 0); ctx.lineTo(s * 0.46, 0);
          ctx.moveTo(-s * 0.14, s * 0.36); ctx.lineTo(-s * 0.2, s * 0.72);
          ctx.moveTo(s * 0.14, s * 0.36); ctx.lineTo(s * 0.2, s * 0.72); ctx.stroke();
          ctx.fillStyle = "#e63946";
          ctx.beginPath(); ctx.arc(0, s * 0.06, s * 0.07, 0, Math.PI * 2); ctx.arc(0, s * 0.24, s * 0.07, 0, Math.PI * 2); ctx.fill();
        } else {
          // 迷你圣诞袜
          ctx.fillStyle = "#d93644";
          drawRoundedRect(ctx, -s * 0.26, -s * 0.45, s * 0.52, s * 0.72, s * 0.14); ctx.fill();
          drawRoundedRect(ctx, -s * 0.26, s * 0.08, s * 0.76, s * 0.36, s * 0.18); ctx.fill();
          ctx.fillStyle = "#ffffff";
          drawRoundedRect(ctx, -s * 0.32, -s * 0.52, s * 0.64, s * 0.22, s * 0.09); ctx.fill();
        }
        ctx.restore();
      }

      function drawPhotoCard(node, p, isFocused) {
        const baseW = 54 * p.scale, targetW = Math.min(W * 0.66, H * 0.44, 290);
        const w = lerp(baseW, targetW, node.zoom), h = w * 1.18;
        const x = lerp(p.x, W * 0.5, node.zoom), y = lerp(p.y, H * 0.5, node.zoom);
        node.screenX = x; node.screenY = y; node.screenSize = Math.max(w, h);
        ctx.save(); ctx.translate(x, y);

        // 挂在树上时顶部增加金色挂钩小圆环
        if (node.zoom < 0.35) {
          ctx.strokeStyle = "rgba(255, 224, 144, 0.85)";
          ctx.lineWidth = Math.max(1, w * 0.025);
          ctx.beginPath(); ctx.arc(0, -h / 2 - w * 0.04, Math.max(2, w * 0.055), 0, Math.PI * 2); ctx.stroke();
        }

        const pad = w * 0.08;
        ctx.shadowColor = isFocused ? "rgba(255,224,138,0.95)" : "rgba(255,232,178,0.65)";
        ctx.shadowBlur = isFocused ? 28 : 12;
        ctx.fillStyle = "#fffdf8"; ctx.strokeStyle = "rgba(250,218,146,0.85)";
        ctx.lineWidth = Math.max(1, w * 0.018);
        drawRoundedRect(ctx, -w / 2, -h / 2, w, h, Math.max(3, w * 0.045));
        ctx.fill(); ctx.stroke();
        ctx.shadowBlur = 0;
        const imgW = w - pad * 2, imgH = imgW;
        if (node.photo.img && node.photo.img.complete) {
          ctx.save();
          drawRoundedRect(ctx, -imgW / 2, -h / 2 + pad, imgW, imgH, Math.max(2, w * 0.025));
          ctx.clip();
          const iw = node.photo.img.naturalWidth || 1, ih = node.photo.img.naturalHeight || 1;
          const side = Math.min(iw, ih);
          ctx.drawImage(node.photo.img, (iw - side) / 2, (ih - side) / 2, side, side, -imgW / 2, -h / 2 + pad, imgW, imgH);
          ctx.restore();
        }
        if (w > 46 && node.photo.caption) {
          ctx.fillStyle = "#475569"; ctx.font = `${Math.max(9, Math.round(w * 0.075))}px -apple-system, sans-serif`;
          ctx.textAlign = "center"; ctx.textBaseline = "middle";
          ctx.fillText(node.photo.caption, 0, h / 2 - (h - imgH - pad) * 0.45, imgW);
        }
        ctx.restore();
      }

      function drawGift(g, p) {
        const s = g.size * p.scale;
        if (s < 3) return;
        ctx.save(); ctx.translate(p.x, p.y);
        ctx.fillStyle = g.style.box;
        drawRoundedRect(ctx, -s / 2, -s / 2, s, s * 0.88, Math.max(2, s * 0.12));
        ctx.fill();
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
        rotY = lerp(rotY, targetRotY, Math.min(1, dt * 7.5));
        pitch = lerp(pitch, targetPitch, Math.min(1, dt * 7.5));
        scatter = lerp(scatter, targetScatter, Math.min(1, dt * 5.2));
        focusOverlayAlpha = lerp(focusOverlayAlpha, focusedPhotoIdx !== -1 ? 0.45 : 0, Math.min(1, dt * 6));

        const scale3D = Math.min(W, H) / (isMobile ? 490 : 560);
        drawAtmosphere(t, dt);

        // 树底暖金魔法星环
        for (const d of baseRingDots) {
          const ang = d.angle + t * d.speed * 0.42;
          const r = d.r * (1 + scatter * 0.55);
          const p = project3D(Math.cos(ang) * r, 202 + Math.sin(t * 2 + d.phase) * 3, Math.sin(ang) * r, scale3D);
          const a = (0.35 + 0.55 * Math.sin(t * 3 + d.phase)) * (1 - scatter * 0.45);
          ctx.fillStyle = `rgba(255, 224, 144, ${Math.max(0, a)})`;
          ctx.beginPath(); ctx.arc(p.x, p.y, Math.max(0.9, 1.8 * p.scale), 0, Math.PI * 2); ctx.fill();
        }

        // 上升暖金星尘粒子（营造圣诞夜温暖呼吸感）
        for (const em of risingEmbers) {
          em.y -= em.vy * dt;
          if (em.y < -200) em.y = 205;
          const p = project3D(em.x * (1 + scatter * 0.6), em.y, em.z * (1 + scatter * 0.6), scale3D);
          const a = 0.25 + 0.55 * (0.5 + 0.5 * Math.sin(t * 3.5 + em.phase));
          ctx.fillStyle = `rgba(255, 214, 128, ${a})`;
          ctx.beginPath(); ctx.arc(p.x, p.y, Math.max(0.7, em.size * p.scale), 0, Math.PI * 2); ctx.fill();
        }

        const drawList = [];
        for (const tp of treeParticles) {
          const p = project3D(lerp(tp.tx, tp.sx, scatter), lerp(tp.ty, tp.sy, scatter), lerp(tp.tz, tp.sz, scatter), scale3D);
          drawList.push({ type: "particle", z: p.z, p, tp });
        }
        for (const sp of spiralParticles) {
          const p = project3D(lerp(sp.tx, sp.sx, scatter), lerp(sp.ty, sp.sy, scatter), lerp(sp.tz, sp.sz, scatter), scale3D);
          drawList.push({ type: "spiral", z: p.z, p, sp });
        }
        for (const rp of ribbonParticles) {
          const p = project3D(lerp(rp.tx, rp.sx, scatter), lerp(rp.ty, rp.sy, scatter), lerp(rp.tz, rp.sz, scatter), scale3D);
          drawList.push({ type: "ribbon", z: p.z, p, rp });
        }
        for (const orn of ornaments) {
          const p = project3D(lerp(orn.tx, orn.sx, scatter), lerp(orn.ty, orn.sy, scatter), lerp(orn.tz, orn.sz, scatter), scale3D);
          drawList.push({ type: "ornament", z: p.z, p, orn });
        }
        for (const ch of charms) {
          const p = project3D(lerp(ch.tx, ch.sx, scatter), lerp(ch.ty, ch.sy, scatter), lerp(ch.tz, ch.sz, scatter), scale3D);
          drawList.push({ type: "charm", z: p.z, p, ch });
        }
        for (const g of gifts) {
          const p = project3D(lerp(g.tx, g.sx, scatter), lerp(g.ty, g.sy, scatter), lerp(g.tz, g.sz, scatter), scale3D);
          drawList.push({ type: "gift", z: p.z, p, g });
        }
        photoNodes.forEach((node, idx) => {
          const isFocused = idx === focusedPhotoIdx;
          node.zoom = lerp(node.zoom, isFocused ? 1 : 0, Math.min(1, dt * 8));
          const p = project3D(lerp(node.tx, node.sx, scatter), lerp(node.ty, node.sy, scatter) + Math.sin(t * 1.8 + idx) * 5, lerp(node.tz, node.sz, scatter), scale3D);
          drawList.push({ type: "photo", z: isFocused ? -9999 : p.z, p, node, isFocused });
        });
        const topP = project3D(0, -190, 0, scale3D);
        drawList.push({ type: "star", z: topP.z - 20, p: topP });
        drawList.sort((a, b) => b.z - a.z);

        for (const item of drawList) {
          if (item.type === "particle") {
            const { p, tp } = item;
            const tw = 0.65 + 0.35 * Math.sin(t * 2.6 + tp.phase);
            ctx.fillStyle = `rgba(${tp.color[0]},${tp.color[1]},${tp.color[2]},${tw * 0.92})`;
            ctx.beginPath(); ctx.arc(p.x, p.y, Math.max(0.8, tp.size * p.scale), 0, Math.PI * 2); ctx.fill();
          } else if (item.type === "spiral") {
            const { p, sp } = item;
            const tw = 0.62 + 0.38 * Math.sin(t * 4.2 + sp.phase);
            const r = Math.max(1.1, sp.size * p.scale);
            ctx.fillStyle = sp.isBulb ? `rgba(255,228,148,${tw * 0.36})` : `rgba(255,210,108,${tw * 0.24})`;
            ctx.beginPath(); ctx.arc(p.x, p.y, r * (sp.isBulb ? 2.7 : 1.9), 0, Math.PI * 2); ctx.fill();
            ctx.fillStyle = sp.isBulb ? `rgba(255,252,226,${tw})` : `rgba(255,242,192,${tw})`;
            ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, Math.PI * 2); ctx.fill();
          } else if (item.type === "ribbon") {
            const { p, rp } = item;
            const r = Math.max(1.2, rp.size * p.scale);
            ctx.fillStyle = "rgba(218, 48, 72, 0.72)";
            ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, Math.PI * 2); ctx.fill();
            ctx.fillStyle = "rgba(255, 224, 152, 0.65)";
            ctx.beginPath(); ctx.arc(p.x, p.y - r * 0.45, r * 0.42, 0, Math.PI * 2); ctx.fill();
          } else if (item.type === "ornament") {
            const { p, orn } = item, r = Math.max(2.2, orn.radius * p.scale);
            const [cr, cg, cb] = orn.color;
            const grad = ctx.createRadialGradient(p.x - r * 0.3, p.y - r * 0.3, r * 0.1, p.x, p.y, r);
            grad.addColorStop(0, "#fff"); grad.addColorStop(0.45, `rgb(${cr},${cg},${cb})`); grad.addColorStop(1, `rgba(${cr},${cg},${cb},0.22)`);
            ctx.fillStyle = grad; ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, Math.PI * 2); ctx.fill();
          } else if (item.type === "charm") {
            drawCharm(item.ch, item.p, t);
          } else if (item.type === "gift") {
            drawGift(item.g, item.p);
          } else if (item.type === "star") {
            drawTopStar(item.p, t);
          } else if (item.type === "photo") {
            if (item.isFocused && focusOverlayAlpha > 0.02) {
              ctx.fillStyle = `rgba(3, 8, 18, ${focusOverlayAlpha})`;
              ctx.fillRect(0, 0, W, H);
            }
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

        if (handCursor.active) {
          ctx.save();
          const r = handCursor.pinch ? 14 : 9;
          ctx.fillStyle = handCursor.pinch ? "rgba(255, 224, 96, 0.94)" : "rgba(130, 245, 218, 0.82)";
          ctx.shadowColor = handCursor.pinch ? "#ffd94a" : "#7bf0d2";
          ctx.shadowBlur = 18;
          ctx.beginPath(); ctx.arc(handCursor.x, handCursor.y, r, 0, Math.PI * 2); ctx.fill();
          ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 2; ctx.stroke();
          ctx.restore();
        }
        requestAnimationFrame(animate);
      }

      // 鼠标/触控兜底交互
      canvas.addEventListener("pointerdown", (e) => {
        isDragging = true; lastPtrX = ptrDownX = e.clientX; lastPtrY = ptrDownY = e.clientY;
      });
      window.addEventListener("pointermove", (e) => {
        if (!isDragging) return;
        targetRotY += (e.clientX - lastPtrX) * 0.009;
        targetPitch = Math.max(-0.42, Math.min(0.55, targetPitch + (e.clientY - lastPtrY) * 0.005));
        lastPtrX = e.clientX; lastPtrY = e.clientY;
      });
      window.addEventListener("pointerup", (e) => {
        if (!isDragging) return;
        isDragging = false;
        if (Math.hypot(e.clientX - ptrDownX, e.clientY - ptrDownY) < 10) handleCanvasClick(e.clientX, e.clientY);
      });

      function handleCanvasClick(cx, cy) {
        if (focusedPhotoIdx !== -1) {
          focusedPhotoIdx = -1;
          setModeStatus(targetScatter > 0.5 ? "散开星空" : "聚合圣诞树");
          return;
        }
        let hit = -1, bestDist = Infinity;
        photoNodes.forEach((n, i) => {
          const d = Math.hypot(cx - n.screenX, cy - n.screenY);
          if (d < Math.max(40, n.screenSize * 0.62) && d < bestDist) { bestDist = d; hit = i; }
        });
        if (hit !== -1) {
          focusedPhotoIdx = hit;
          setModeStatus("正在查看回忆照片 · 点击任意处返回");
        }
      }

      function setScatterState(val, reason) {
        targetScatter = val ? 1 : 0;
        if (!val) focusedPhotoIdx = -1;
        document.getElementById("scatterBtnLabel").textContent = val ? "聚合圣诞树" : "散开星空";
        document.getElementById("scatterToggleBtn").classList.toggle("active", !!val);
        if (reason) setModeStatus(reason, gestureEnabled);
      }

      // 1 帧即时响应 + 260ms 极短冷却锁（大幅提高跟手度与灵敏度）
      function triggerGestureImmediate(gType, cursorX, cursorY, detailLabel) {
        const camTag = document.getElementById("camTag");
        if (detailLabel) camTag.textContent = detailLabel;

        const now = performance.now();
        if (gType === confirmedGesture || now - lastTriggerTime < 260) return;
        confirmedGesture = gType;
        lastTriggerTime = now;

        const badge = document.getElementById("gestureLiveBadge");
        if (gType === "OPEN") {
          focusedPhotoIdx = -1;
          setScatterState(true, "手势：张开手掌 · 粒子散开星空");
          badge.textContent = "已识别：张开散开"; badge.classList.add("active");
        } else if (gType === "FIST") {
          focusedPhotoIdx = -1;
          setScatterState(false, "手势：握拳 · 聚合圣诞树");
          badge.textContent = "已识别：握拳聚合"; badge.classList.add("active");
        } else if (gType === "PINCH") {
          let best = 0, bestD = Infinity;
          photoNodes.forEach((n, i) => {
            const d = Math.hypot(cursorX - n.screenX, cursorY - n.screenY);
            if (d < bestD) { bestD = d; best = i; }
          });
          focusedPhotoIdx = best;
          setModeStatus("手势：OK 捏合 · 放大回忆照片", true);
          badge.textContent = "已识别：捏合看图"; badge.classList.add("active");
        }
      }

      // ======================== 高灵敏度双引擎手势识别 ========================
      function loadScriptWithTimeout(src, ms = 3600) {
        return new Promise((resolve, reject) => {
          if (document.querySelector(`script[src="${src}"]`)) return resolve();
          const s = document.createElement("script");
          const timer = setTimeout(() => { s.remove(); reject(new Error("timeout")); }, ms);
          s.src = src; s.crossOrigin = "anonymous";
          s.onload = () => { clearTimeout(timer); resolve(); };
          s.onerror = () => { clearTimeout(timer); s.remove(); reject(new Error("error")); };
          document.head.appendChild(s);
        });
      }

      async function loadMediaPipeHands() {
        const ver = "0.4.1675469240";
        const mirrors = [
          `https://cdn.jsdelivr.net/npm/@mediapipe/hands@${ver}/`,
          `https://fastly.jsdelivr.net/npm/@mediapipe/hands@${ver}/`,
          `https://unpkg.com/@mediapipe/hands@${ver}/`
        ];
        for (const base of mirrors) {
          try {
            await loadScriptWithTimeout(base + "hands.js", 3400);
            if (window.Hands) return base;
          } catch (_) {}
        }
        return null;
      }

      function classifyMediaPipeHand(lm) {
        const wrist = lm[0];
        const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
        const palmSize = Math.max(0.045, dist(wrist, lm[9]));

        const indexExt  = dist(lm[8], wrist)  > dist(lm[6], wrist)  * 1.05 ? 1 : 0;
        const middleExt = dist(lm[12], wrist) > dist(lm[10], wrist) * 1.05 ? 1 : 0;
        const ringExt   = dist(lm[16], wrist) > dist(lm[14], wrist) * 1.05 ? 1 : 0;
        const pinkyExt  = dist(lm[20], wrist) > dist(lm[18], wrist) * 1.05 ? 1 : 0;
        const totalExt = indexExt + middleExt + ringExt + pinkyExt;
        const otherExt = middleExt + ringExt + pinkyExt;

        // 1. 握拳绝对优先（<=1 指伸直即秒合）
        if (totalExt <= 1) {
          return { type: "FIST", label: `握拳(${totalExt}指) · 聚合` };
        }
        // 2. OK 捏合看图（容错放宽到 0.48，且其余手指至少伸直 1 根）
        const pinchRatio = dist(lm[4], lm[8]) / palmSize;
        if (pinchRatio < 0.48 && otherExt >= 1) {
          return { type: "PINCH", label: "OK捏合 · 看图" };
        }
        // 3. 张开手掌（>=3 指伸直即秒散）
        if (totalExt >= 3) {
          return { type: "OPEN", label: `张开(${totalExt + 1}指) · 散开` };
        }
        return { type: "MOVE", label: `识别中(${totalExt}指)` };
      }

      // 高灵敏离线动作手势引擎（4.5秒内没加载出21点模型自动接管，单手轻挥即可秒开秒合）
      function startLocalVisionFallback(video) {
        if (!gestureEnabled || gestureEngine === "local_cv") return;
        clearTimeout(watchdogTimer);
        gestureEngine = "local_cv";

        const work = document.createElement("canvas");
        work.width = 96; work.height = 72;
        const wctx = work.getContext("2d", { willReadFrequently: true });
        let prevGray = null, smoothX = 0.5, smoothY = 0.5, lastTick = 0;
        let calmFrames = 0;

        document.getElementById("camTag").textContent = "极速手势 · 挥手散开";
        setModeStatus("极速手势运行中：挥手即散开 · 停手 0.5 秒自动聚合", true);
        showToast("已启极速手势：挥手散开，停手自动聚合");

        function loop(now) {
          if (!gestureEnabled || gestureEngine !== "local_cv") return;
          if (now - lastTick >= 45 && video.readyState >= 2 && video.videoWidth > 0) {
            lastTick = now;
            wctx.save(); wctx.scale(-1, 1); wctx.drawImage(video, -96, 0, 96, 72); wctx.restore();
            if (showPreview) {
              pctx.save(); pctx.scale(-1, 1); pctx.drawImage(video, -144, 0, 144, 108); pctx.restore();
            }

            const data = wctx.getImageData(0, 0, 96, 72).data;
            const gray = new Uint8Array(96 * 72);
            let motionCount = 0, sumX = 0, sumY = 0;
            for (let i = 0, p = 0; i < data.length; i += 4, p++) {
              const g = (data[i] * 77 + data[i + 1] * 150 + data[i + 2] * 29) >> 8;
              gray[p] = g;
              if (prevGray && Math.abs(g - prevGray[p]) > 15) {
                motionCount++;
                sumX += p % 96;
                sumY += (p / 96) | 0;
              }
            }
            prevGray = gray;

            const ratio = motionCount / (96 * 72);
            const pct = Math.min(100, Math.round(ratio * 1000));

            if (ratio > 0.012) {
              const cx = (sumX / motionCount) / 96, cy = (sumY / motionCount) / 72;
              smoothX = lerp(smoothX, cx, 0.42);
              smoothY = lerp(smoothY, cy, 0.42);
              handCursor.active = true; handCursor.x = smoothX * W; handCursor.y = smoothY * H; handCursor.pinch = false;

              const dx = smoothX - 0.5;
              if (Math.abs(dx) > 0.08) targetRotY += dx * 0.16;

              if (showPreview) {
                pctx.fillStyle = "#4ade80";
                pctx.beginPath(); pctx.arc(smoothX * 144, smoothY * 108, 5.5, 0, Math.PI * 2); pctx.fill();
              }
            } else {
              handCursor.active = false;
            }

            // 1 帧瞬间散开（ratio > 0.028 即可触发，单手轻松达到）
            if (ratio > 0.028) {
              calmFrames = 0;
              triggerGestureImmediate("OPEN", handCursor.x, handCursor.y, `挥手 ${pct}% · 散开`);
            } else if (ratio < 0.018) {
              calmFrames++;
              document.getElementById("camTag").textContent = targetScatter > 0.5 ? "停手中 · 即将聚合" : "极速就绪 · 挥手散开";
              if (calmFrames >= 10 && targetScatter > 0.5) {
                triggerGestureImmediate("FIST", W * 0.5, H * 0.5, "停手 · 自动聚合");
              }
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
          if (isWeChat) {
            setModeStatus("微信内不支持摄像头 · 点右上角「…」用浏览器打开");
            showToast("请点微信右上角「…」在系统浏览器中打开以使用手势", 4500);
          } else {
            setModeStatus("当前浏览器不支持摄像头 · 可直接触控旋转");
          }
          return;
        }

        try {
          const video = document.getElementById("camVideo");
          gestureStream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: "user", width: { ideal: 320 }, height: { ideal: 240 } },
            audio: false
          });
          video.srcObject = gestureStream;
          video.setAttribute("playsinline", "true");
          video.setAttribute("webkit-playsinline", "true");
          await video.play();

          banner.classList.remove("show");
          gestureEnabled = true;
          btn.classList.add("active");
          if (isMobile) setPreviewOpen(true);

          document.getElementById("camTag").textContent = "加载模型中…";
          setModeStatus("摄像头已开启，正在启动手势识别…", true);

          const mpInputCanvas = document.createElement("canvas");
          mpInputCanvas.width = 224;
          mpInputCanvas.height = 168;
          const mpCtx = mpInputCanvas.getContext("2d");

          let gotFirstResult = false;
          clearTimeout(watchdogTimer);
          watchdogTimer = setTimeout(() => {
            if (gestureEnabled && !gotFirstResult) {
              startLocalVisionFallback(video);
            }
          }, 4500);

          const mirrorBase = await loadMediaPipeHands();
          if (!gestureEnabled || gestureEngine === "local_cv") return;

          if (mirrorBase && window.Hands) {
            gestureEngine = "mediapipe";
            const hands = new window.Hands({ locateFile: (file) => mirrorBase + file });
            hands.setOptions({
              maxNumHands: 1,
              modelComplexity: 0,
              minDetectionConfidence: 0.4,
              minTrackingConfidence: 0.4
            });

            hands.onResults((res) => {
              if (!gestureEnabled || gestureEngine !== "mediapipe") return;
              if (!gotFirstResult) {
                gotFirstResult = true;
                clearTimeout(watchdogTimer);
                document.getElementById("camTag").textContent = "21点极速就绪";
                setModeStatus("手势已就绪：张开秒散 · 握拳秒合 · OK手势看图", true);
                showToast("21 点手势已就绪！张开手掌散开，握拳聚合");
              }

              if (showPreview) pctx.drawImage(mpInputCanvas, 0, 0, 144, 108);

              const lm = res.multiHandLandmarks && res.multiHandLandmarks[0];
              if (!lm) {
                handCursor.active = false;
                document.getElementById("camTag").textContent = "请把整只手放进镜头";
                return;
              }

              if (showPreview) {
                pctx.fillStyle = "#4ade80";
                for (const pt of lm) {
                  pctx.beginPath(); pctx.arc(pt.x * 144, pt.y * 108, 2.5, 0, Math.PI * 2); pctx.fill();
                }
              }

              const ix = lm[8].x * W, iy = lm[8].y * H;
              handCursor.active = true; handCursor.x = ix; handCursor.y = iy;

              // 微死区非线性旋转加速（手在正中央稳稳看树，偏左/偏右丝滑转动）
              const dx = lm[9].x - 0.5;
              if (Math.abs(dx) > 0.06) targetRotY += (dx - Math.sign(dx) * 0.06) * 0.14;
              targetPitch = lerp(targetPitch, (lm[9].y - 0.5) * 0.6, 0.16);

              const gRes = classifyMediaPipeHand(lm);
              handCursor.pinch = gRes.type === "PINCH";
              if (gRes.type === "OPEN" || gRes.type === "FIST" || gRes.type === "PINCH") {
                triggerGestureImmediate(gRes.type, ix, iy, gRes.label);
              } else {
                document.getElementById("camTag").textContent = gRes.label;
              }
            });

            let busy = false, lastSent = 0;
            const minGap = isMobile ? 45 : 30;

            async function pump(now) {
              if (!gestureEnabled || gestureEngine !== "mediapipe") return;
              if (video.readyState >= 2 && video.videoWidth > 0 && video.videoHeight > 0) {
                mpCtx.save(); mpCtx.scale(-1, 1); mpCtx.drawImage(video, -224, 0, 224, 168); mpCtx.restore();
                if (!gotFirstResult && showPreview) pctx.drawImage(mpInputCanvas, 0, 0, 144, 108);
                if (!busy && now - lastSent >= minGap) {
                  busy = true; lastSent = now;
                  try { await hands.send({ image: mpInputCanvas }); }
                  catch (_) { busy = false; startLocalVisionFallback(video); return; }
                  busy = false;
                }
              }
              requestAnimationFrame(pump);
            }
            requestAnimationFrame(pump);
          } else {
            startLocalVisionFallback(video);
          }
        } catch (err) {
          if (isAutoAttempt) {
            banner.classList.add("show");
            setModeStatus("点下方按钮开启手势 · 现可直接触控旋转");
          } else {
            if (isWeChat) showToast("微信内置浏览器限制摄像头，请点右上角「…」用系统浏览器打开", 4500);
            else showToast(`摄像头启动失败（${err && err.name ? err.name : "权限被拒"}）`, 3800);
            setModeStatus("未授权摄像头 · 可直接触控旋转/点照片");
          }
        }
      }

      function stopGestureControl() {
        clearTimeout(watchdogTimer);
        gestureEnabled = false; gestureEngine = "none"; handCursor.active = false; confirmedGesture = "";
        document.getElementById("gestureBtn").classList.remove("active");
        document.getElementById("camTag").textContent = "已暂停";
        if (gestureStream) { gestureStream.getTracks().forEach((tr) => tr.stop()); gestureStream = null; }
        setModeStatus("已暂停手势 · 点右侧「手势」可重新开启", false);
      }

      document.getElementById("gestureBtn").addEventListener("click", () => {
        if (gestureEnabled) stopGestureControl(); else startGestureControl(false);
      });
      document.getElementById("gestureBanner").addEventListener("click", () => startGestureControl(false));
      document.getElementById("togglePreviewBtn").addEventListener("click", () => setPreviewOpen(!showPreview));

      document.getElementById("scatterToggleBtn").addEventListener("click", () => {
        setScatterState(targetScatter < 0.5, targetScatter < 0.5 ? "散开星空 · 点击照片可放大" : "聚合圣诞树");
      });
      document.getElementById("replayBtn").addEventListener("click", () => {
        focusedPhotoIdx = -1; scatter = 1; targetScatter = 0; targetRotY += Math.PI * 0.8;
        setScatterState(false, "重播聚合 · 星光归位");
      });
      document.getElementById("zenBtn").addEventListener("click", () => {
        const isZen = document.body.classList.toggle("zen-mode");
        document.getElementById("zenBtnLabel").textContent = isZen ? "显示界面" : "净化背景";
      });
      document.getElementById("fsBtn").addEventListener("click", () => {
        if (!document.fullscreenElement) document.documentElement.requestFullscreen?.().catch(() => {});
        else document.exitFullscreen?.().catch(() => {});
      });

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
        document.getElementById("musicBtn").classList.toggle("active", musicPlaying);
        document.getElementById("musicBtnLabel").textContent = musicPlaying ? "播放中" : "音乐";
        if (musicPlaying) {
          audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
          audioCtx.resume?.();
          scheduleNextNote();
        } else {
          clearTimeout(musicTimer);
        }
      });

      function renderGalleryGrid() {
        const grid = document.getElementById("galleryGrid");
        grid.innerHTML = "";
        photos.forEach((p, idx) => {
          const item = document.createElement("div");
          item.className = "thumb-item";
          item.innerHTML = `<img src="${p.src}" alt="" /><div class="thumb-cap">${p.caption || "美好回忆"}</div><button class="thumb-del" title="移除">×</button>`;
          item.querySelector(".thumb-del").addEventListener("click", () => {
            if (photos.length <= 1) { showToast("至少保留 1 张照片哦"); return; }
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
              showToast(`已将 ${loaded} 张照片挂上圣诞树`);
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
        showToast("专属祝福已更新");
      });
      document.getElementById("shareBtn").addEventListener("click", async () => {
        try { await navigator.clipboard.writeText(window.location.href); showToast("已复制当前专属链接"); }
        catch (_) { showToast("请复制浏览器地址栏链接分享给朋友"); }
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
      initSceneObjects();
      loadGreetingFromHash();
      resize();
      requestAnimationFrame(animate);

      if (isMobile) {
        document.getElementById("gestureBanner").classList.add("show");
        if (isWeChat) {
          document.getElementById("gestureBannerText").textContent = "微信请点右上角「…」用浏览器打开再点此开手势";
        }
        setModeStatus("点下方按钮开启手势 · 支持拖拽与点击照片");
      } else {
        setTimeout(() => startGestureControl(true), 450);
      }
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
    print(f"已导出 v5 圣诞树网页: {output_path.resolve()}")


def serve(host: str, port: int, open_browser: bool) -> None:
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer((host, port), TreeHandler) as httpd:
        local_url = f"http://127.0.0.1:{port}"
        print(f"Aurora Noël 3D 粒子圣诞树 v5 已启动：{local_url}")
        if host == "0.0.0.0":
            print(f"局域网地址：http://{get_lan_ip()}:{port}")
        if open_browser:
            threading.Timer(0.4, lambda: webbrowser.open(local_url)).start()
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n已停止服务")


def main() -> None:
    parser = argparse.ArgumentParser(description="Aurora Noël 3D 粒子圣诞树 v5")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--export", metavar="FILE")
    args = parser.parse_args()
    if args.export:
        export_html(Path(args.export))
    else:
        serve(args.host, args.port, open_browser=not args.no_browser)


if __name__ == "__main__":
    main()
