import sharp from "sharp";
import { readFileSync } from "node:fs";
const logo = readFileSync("public/mark.svg", "utf8")
  .split("<path")[1]
  .split("</svg>")[0];
for (const size of [192, 512])
  await sharp(
    Buffer.from(
      `<svg width="${size}" height="${size}" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><rect width="64" height="64" fill="#09090b"/><g transform="translate(11 12)"><path${logo}</g></svg>`,
    ),
  )
    .png()
    .toFile("public/icon-" + size + ".png");
