import { ImageResponse } from "next/og";

export const alt = "Rolevani: internships and jobs in India from many public sources, in one list";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function ShareImage() {
  return new ImageResponse(
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        width: "100%",
        height: "100%",
        padding: 80,
        background: "#f6f8f8",
        color: "#141b1d",
      }}
    >
      <div style={{ display: "flex", fontSize: 44 }}>Rolevani</div>
      <div style={{ display: "flex", fontSize: 76, lineHeight: 1.15 }}>
        Internships and jobs in India, from many public sources, in one list.
      </div>
      <div style={{ display: "flex", height: 10, width: 200, background: "#0b6b4f" }} />
    </div>,
    size,
  );
}
