"use strict";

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
      x: area.x + area.width - 356,
      y: area.y + area.height - 276,
      width: 340,
      height: 260,
    };
  }
  const height = Math.max(460, Math.min(500, Math.round(area.height * 0.46)));
  return {
    x: area.x + 12,
    y: area.y + area.height - height - 12,
    width: Math.max(860, area.width - 24),
    height,
  };
}

function nextLayout(current) {
  return current === "horizontal" ? "vertical" : "horizontal";
}

function shapeOk(layoutName, bounds, workArea) {
  if (!bounds || !workArea) return false;
  const width = Number(bounds.width) || 0;
  const height = Number(bounds.height) || 0;
  if (width < 200 || height < 64) return false;
  if (layoutName === "horizontal") {
    return width > height && width >= Math.min(860, Math.max(640, workArea.width - 40));
  }
  if (layoutName === "vertical") {
    return height > width && width <= 560 && height >= Math.min(480, workArea.height - 40);
  }
  if (layoutName === "min") return width <= 400 && height <= 320;
  return false;
}

function boundsForLayout(layoutName, workArea, saved) {
  const fresh = defaultBounds(layoutName, workArea);
  if (!shapeOk(layoutName, saved, workArea)) return fresh;
  return clampBounds(saved, workArea);
}

function clampBounds(bounds, workArea) {
  const area = workArea || { x: 0, y: 0, width: 1440, height: 900 };
  const width = Math.max(280, Math.min(bounds.width, area.width));
  const height = Math.max(64, Math.min(bounds.height, area.height));
  let x = bounds.x;
  let y = bounds.y;
  if (x + width < area.x + 80) x = area.x;
  if (y + height < area.y + 40) y = area.y;
  if (x > area.x + area.width - 80) x = area.x + area.width - width;
  if (y > area.y + area.height - 40) y = area.y + area.height - height;
  return { x, y, width, height };
}

module.exports = { defaultBounds, clampBounds, nextLayout, shapeOk, boundsForLayout };
