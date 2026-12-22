import React from "react";
import { Lightbulb, TreePine, Droplets } from "lucide-react";

function Marker({ x, y, icon: Icon, color }) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <ellipse rx="16" ry="4" cy="9" fill="#102e41" opacity=".18" />
      <path
        d="M0 0Q-29-26-29-44a29 29 0 0 1 58 0Q29-26 0 0"
        fill={color}
        stroke="white"
        strokeWidth="3"
      />
      <Icon x="-13" y="-57" width="26" height="26" color="white" />
    </g>
  );
}

function Tower({ x, w, h, shade, glass = "windows" }) {
  return (
    <g transform={`translate(${x} ${410 - h})`}>
      <rect width={w} height={h} fill={shade} />
      <rect x="4" y="6" width={w - 8} height={h - 6} fill={`url(#${glass})`} />
      <path d={`M${w} 0l15 9v${h}h-15Z`} fill="#164554" opacity=".84" />
      <rect x="5" y="-6" width={w / 2} height="6" fill={shade} />
    </g>
  );
}

export default function City() {
  return (
    <svg
      viewBox="0 0 800 500"
      aria-hidden="true"
      width="100%"
      style={{ display: "block" }}
    >
      <defs>
        <pattern
          id="windows"
          width="11"
          height="14"
          patternUnits="userSpaceOnUse"
        >
          <rect width="6" height="8" fill="#fff9d8" opacity=".79" />
        </pattern>
        <pattern id="lines" width="8" height="10" patternUnits="userSpaceOnUse">
          <rect width="3" height="10" fill="#caf0e3" opacity=".64" />
        </pattern>
        <g id="tree">
          <path d="M0 0c-32 1-20-55 1-62C20-52 31 0 0 0" fill="currentColor" />
          <path d="M0-62V0C30 0 18-50 0-62" fill="#0c5054" opacity=".32" />
          <path
            d="M0 12v-50m0 16 9-12M0-13l-9-12"
            fill="none"
            stroke="#153e47"
            strokeWidth="2.5"
          />
        </g>
        <g id="pylon">
          <path
            fill="#0d4053"
            fillRule="evenodd"
            d="M-30 0h60v190h-60zM-17 152h34V57Q17 42 0 29Q-17 42-17 57Z"
          />
          <path d="M-30 0h7v164h-7zm47 44h5v115h-5z" fill="#428080" />
          <path d="M-34 0h68v8h-68zM-37 166h74v25h-74z" fill="#12364a" />
        </g>
      </defs>
      <circle cx="445" cy="266" r="217" fill="#d9eee6" />
      <circle cx="554" cy="147" r="73" fill="#ffcb73" />
      <path
        fill="white"
        d="M80 190q0-19 22-18 15-43 59-22 16 6 19 22 28-5 33 18zm406-73q8-22 26-16 13-38 47-14 11 6 12 16 19-4 29 14z"
      />
      <path
        stroke="#366575"
        strokeWidth="2.4"
        fill="none"
        d="M240 109q10-5 16 5 6-12 16-11m-8 25q7-3 12 3 5-8 12-7M630 56q10-5 15 4 5-12 16-10"
      />
      {Array.from({ length: 20 }, (_, i) => (
        <rect
          key={i}
          x={89 + i * 34}
          y={202 + ((i * 53) % 92)}
          width={34 + (i % 4) * 6}
          height={208 - ((i * 53) % 92)}
          fill={["#badbd5", "#a8d1cb", "#c4e2d9"][i % 3]}
        />
      ))}
      <path d="M388 130V24m-4 104V72h8v56" stroke="#154655" strokeWidth="4" />
      <path
        fill="#1a5d69"
        d="M350 386V172h9v-39h10v-26h10V86h18v21h10v26h10v39h9v214z"
      />
      <path
        fill="url(#lines)"
        d="M357 386V178h9v-39h11v-25h22v25h9v39h8v208z"
      />
      <Tower x={183} w={49} h={165} shade="#589f99" />
      <Tower x={250} w={62} h={229} shade="#346779" glass="lines" />
      <Tower x={303} w={57} h={145} shade="#ed9569" />
      <Tower x={409} w={45} h={208} shade="#67aaa5" />
      <Tower x={465} w={69} h={159} shade="#347981" glass="lines" />
      <Tower x={119} w={48} h={110} shade="#eeb46c" />
      <Tower x={213} w={67} h={97} shade="#18465a" />
      <Tower x={348} w={57} h={109} shade="#137572" />
      <path fill="#77ad82" d="M40 424q73-137 191-34 69-87 165 34z" />
      {[
        72, 106, 146, 189, 224, 266, 299, 345, 386, 416, 457, 485, 526, 574,
        641, 705, 745,
      ].map((x, i) => (
        <use
          key={x}
          href="#tree"
          transform={`translate(${x} 410) scale(${0.75 + (i % 4) * 0.22})`}
          color={["#348977", "#77af69", "#105b60", "#b6c967"][i % 4]}
        />
      ))}
      <path d="M34 423H800v77H145l-90-17 168-15L0 449l124-12z" fill="#9dd8cd" />
      <path d="M52 421H800" stroke="#173f50" strokeWidth="9" />
      <path
        d="M75 452h100m41-13h92m47 18h109m-84 24h129m14-39h80m48 34h174"
        stroke="white"
        strokeWidth="4"
      />
      <g stroke="#214b59" fill="none">
        <path d="M306 362Q462 340 589 235Q677 335 839 346" strokeWidth="4" />
        {Array.from({ length: 24 }, (_, i) => {
          const t = i / 24,
            x = 306 + 566 * t;
          const y =
            t < 0.5
              ? 362 - 44 * t - 332 * t * t
              : 235 + 400 * (t - 0.5) - 390 * (t - 0.5) ** 2;
          return <path key={i} d={`M${x} ${y}V365`} strokeWidth="1.8" />;
        })}
      </g>
      <use href="#pylon" transform="translate(589 219) scale(1.17)" />
      <path d="M292 365H800" stroke="#122f43" strokeWidth="15" />
      <path d="M290 355H800" stroke="#fff4ce" strokeWidth="3" />
      <g transform="translate(421 340)">
        <path fill="#ffb03e" d="M0 12V4h8l6-9h21l7 9h11v8z" />
        <path fill="#154655" d="M13 4l4-6h6v6zm13 0v-6h7l5 6z" />
        <circle cx="10" cy="12" r="5" />
        <circle cx="43" cy="12" r="5" />
      </g>
      <g transform="translate(214 445)">
        <path fill="#12364a" d="M0 9h127l-15 13H10z" />
        <path fill="white" d="M14 9V-8h19v-10h54l10 10h11V9z" />
        <path
          stroke="#23616b"
          strokeWidth="6"
          strokeDasharray="8 4"
          d="M20 0h86m-68-13h44"
        />
        <path stroke="#ef8354" strokeWidth="5" d="M3 10h121M31-19h55" />
      </g>
      <Marker x={181} y={239} icon={TreePine} color="#06786e" />
      <Marker x={474} y={173} icon={Lightbulb} color="#c9532b" />
      <Marker x={705} y={301} icon={Droplets} color="#126578" />
    </svg>
  );
}
