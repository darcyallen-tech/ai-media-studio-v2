"use strict";

const LAYOUT_VERSION = 2;
const MIN_IDLE = 80;
const MIN_HOVER_WIDTH = 280;
const MIN_HOVER_HEIGHT = 292;
const HORIZONTAL_MIN_HEIGHT = 240;
const HORIZONTAL_DEFAULT_MIN = 270;
const HORIZONTAL_DEFAULT_MAX = 320;
const HORIZONTAL_MIGRATE_HEIGHT = 380;

function defaultBounds(layout, workArea) {
  const area = workArea || { x: 0, y: 0, width: 1440, height: 900 };
  if (layout === "vertical") {
    const width = Math.max(460, Math.min(500, Math.round(area.width * 0.34)));
    return {
      x: area.x + area.width - width - 12,
      y: area.y + 12,
      width,
      height: Math.max(480, area.height - 24),
    };
  }
  if (layout === "min") {
    return {
      x: area.x + area.width - MIN_IDLE - 12,
      y: area.y + area.height - MIN_IDLE - 12,
      width: MIN_IDLE,
      height: MIN_IDLE,
    };
  }
  const height = Math.max(
    HORIZONTAL_DEFAULT_MIN,
    Math.min(HORIZONTAL_DEFAULT_MAX, Math.round(area.height * 0.28)),
  );
  return {
    x: area.x + 12,
    y: area.y + area.height - height - 12,
    width: Math.max(860, area.width - 24),
    height,
  };
}

function hoverBounds(idle, workArea) {
  const area = workArea || { x: 0, y: 0, width: 1440, height: 900 };
  const base = idle || defaultBounds("min", area);
  const width = MIN_HOVER_WIDTH;
  const height = MIN_HOVER_HEIGHT;
  const right = Number(base.x) + Number(base.width);
  const bottom = Number(base.y) + Number(base.height);
  return clampBounds(
    {
      x: right - width,
      y: bottom - height,
      width,
      height,
    },
    area,
    "min-hover",
  );
}

function nextLayout(current) {
  return current === "horizontal" ? "vertical" : "horizontal";
}

function shapeOk(layoutName, bounds, workArea) {
  if (!bounds || !workArea) return false;
  const width = Number(bounds.width) || 0;
  const height = Number(bounds.height) || 0;
  if (width < 64 || height < 64) return false;
  if (layoutName === "horizontal") {
    return width > height && width >= Math.min(860, Math.max(640, workArea.width - 40));
  }
  if (layoutName === "vertical") {
    return height > width && width <= 560 && height >= Math.min(480, workArea.height - 40);
  }
  if (layoutName === "min") return width <= 120 && height <= 120;
  return false;
}

function boundsForLayout(layoutName, workArea, saved) {
  const fresh = defaultBounds(layoutName, workArea);
  if (layoutName === "min") {
    if (saved && Number.isFinite(Number(saved.x)) && Number.isFinite(Number(saved.y))) {
      return clampBounds(
        { x: Number(saved.x), y: Number(saved.y), width: MIN_IDLE, height: MIN_IDLE },
        workArea,
        "min",
      );
    }
    return fresh;
  }
  if (!shapeOk(layoutName, saved, workArea)) return fresh;
  return clampBounds(saved, workArea, layoutName);
}

function clampBounds(bounds, workArea, layoutName) {
  const area = workArea || { x: 0, y: 0, width: 1440, height: 900 };
  const minWidth = layoutName === "min" || layoutName === "min-hover" ? 64 : 280;
  const minHeight = layoutName === "min" || layoutName === "min-hover" ? 64 : 64;
  const width = Math.max(minWidth, Math.min(bounds.width, area.width));
  const height = Math.max(minHeight, Math.min(bounds.height, area.height));
  let x = bounds.x;
  let y = bounds.y;
  if (x + width < area.x + 80) x = area.x;
  if (y + height < area.y + 40) y = area.y;
  if (x > area.x + area.width - 80) x = area.x + area.width - width;
  if (y > area.y + area.height - 40) y = area.y + area.height - height;
  return { x, y, width, height };
}

function migrateWindowState(state) {
  const next = Object.assign(
    {
      layout: "horizontal",
      pinned: false,
      restoreLayout: "horizontal",
      layoutChosen: false,
      bounds: {},
    },
    state || {},
  );
  next.bounds = Object.assign({}, next.bounds || {});
  const version = Number(next.layoutVersion) || 1;
  if (version < LAYOUT_VERSION) {
    const horizontal = next.bounds.horizontal;
    if (horizontal && Number(horizontal.height) > HORIZONTAL_MIGRATE_HEIGHT) {
      delete next.bounds.horizontal;
    }
    if (next.bounds.min) delete next.bounds.min;
    next.layoutVersion = LAYOUT_VERSION;
  }
  return next;
}

function minSizeFor(layoutName) {
  if (layoutName === "min") return { width: 64, height: 64 };
  if (layoutName === "horizontal") return { width: 860, height: HORIZONTAL_MIN_HEIGHT };
  return { width: 360, height: 480 };
}

function windowChrome() {
  return {
    frame: false,
    transparent: true,
    backgroundColor: "#00000000",
    hasShadow: false,
  };
}

module.exports = {
  LAYOUT_VERSION,
  MIN_IDLE,
  HORIZONTAL_MIN_HEIGHT,
  HORIZONTAL_MIGRATE_HEIGHT,
  defaultBounds,
  hoverBounds,
  clampBounds,
  nextLayout,
  shapeOk,
  boundsForLayout,
  migrateWindowState,
  minSizeFor,
  windowChrome,
};
