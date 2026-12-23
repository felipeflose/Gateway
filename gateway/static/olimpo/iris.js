// Íris, a mensageira: desenho próprio (o pacote de imagens não trouxe retrato dela), com os traços que o sistema já usa
// na animação dela (painel-anim/src/mito/iris): manto violeta, cabelo dourado, diadema e túnica clara.
// Arco, asas e corpo são camadas separadas: só se movem por transform, sem redesenhar.
(function () {
  "use strict";
  const ARCO = ["#d9534a", "#e88a3c", "#e6bd45", "#5fa86a", "#3f9fb5", "#4a78c4", "#8a5cc9"];
  let serie = 0;

  const svg = (classe, caixa, corpo) => `<svg class="${classe}" viewBox="${caixa}" aria-hidden="true" focusable="false">${corpo}</svg>`;

  function arco() {
    return svg("iris-arco", "0 0 400 400", ARCO.map((c, i) => `<path d="M${14 + i * 7} 330A${186 - i * 7} ${312 - i * 7} 0 0 1 ${386 - i * 7} 330" fill="none" stroke="${c}" stroke-width="7.6"/>`).join(""));
  }

  /** Uma pena: haste em (0,0), ponta para fora. */
  const pena = (g, x, y, l, w, tom) => `<g transform="translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${g.toFixed(1)})"><path d="M0 0C${(l * 0.25).toFixed(1)} ${-w} ${(l * 0.9).toFixed(1)} ${(-w * 1.05).toFixed(1)} ${l.toFixed(1)} ${(w * 0.35).toFixed(1)}C${(l * 0.88).toFixed(1)} ${(w * 1.05).toFixed(1)} ${(l * 0.3).toFixed(1)} ${w} 0 0Z" fill="${tom}" stroke="#a98f63" stroke-width=".7"/><path d="M4 0Q${(l * 0.5).toFixed(1)} ${(-w * 0.12).toFixed(1)} ${(l * 0.93).toFixed(1)} ${(w * 0.2).toFixed(1)}" fill="none" stroke="#c9b48a" stroke-width=".6"/></g>`;
  /** Asa direita, com o ombro em (0,190) da caixa; a esquerda é a mesma, espelhada no CSS. */
  function asa(lado, k) {
    const fila = (n, a0, a1, l0, l1, w, r0, tom) => Array.from({ length: n }, (_, i) => {
      const f = i / (n - 1), g = a0 + (a1 - a0) * f, x = 8 + r0 * Math.sin(f * 1.9) * 0.9, y = 178 - r0 * (1 - f) * 0.85;
      return pena(g, x, y, l0 + (l1 - l0) * Math.sin(Math.PI * (0.28 + f * 0.6)), w, tom(i, n));
    }).reverse().join("");
    const grad = ARCO.map((c, i) => `<linearGradient id="ip${k}${i}"><stop offset=".1" stop-color="#fffdf6"/><stop offset=".62" stop-color="#f3e8d2"/><stop offset="1" stop-color="${c}" stop-opacity=".78"/></linearGradient>`).join("");
    return svg(`iris-asa ${lado}`, "0 0 190 290", `<defs>${grad}<linearGradient id="ic${k}"><stop stop-color="#fffefa"/><stop offset="1" stop-color="#e6d7b8"/></linearGradient></defs>
      ${fila(13, -78, 66, 84, 132, 13, 62, (i) => `url(#ip${k}${Math.floor((i / 13) * 7)})`)}
      ${fila(11, -74, 62, 60, 88, 12, 54, () => `url(#ic${k})`)}
      ${fila(9, -70, 58, 38, 54, 11, 46, () => `url(#ic${k})`)}
      <path d="M2 196C8 160 18 128 44 112 58 104 70 112 62 124 44 138 34 166 26 200Z" fill="url(#ic${k})" stroke="#a98f63" stroke-width=".8"/>`);
  }

  function corpo(k, caixa = "0 0 400 400") {
    const u = (n) => `url(#${n}${k})`;
    return svg("iris-corpo", caixa, `<defs>
      <radialGradient id="pele${k}" cx=".42" cy=".36" r=".75"><stop stop-color="#fbdcc0"/><stop offset=".6" stop-color="#f0c19b"/><stop offset="1" stop-color="#cf946c"/></radialGradient>
      <linearGradient id="braco${k}" x1="0" x2="1"><stop stop-color="#f7d3b4"/><stop offset="1" stop-color="#d79f78"/></linearGradient>
      <linearGradient id="cab${k}" x1="0" y1="0" x2=".4" y2="1"><stop stop-color="#f7cf72"/><stop offset=".45" stop-color="#dd9a35"/><stop offset="1" stop-color="#a2611c"/></linearGradient>
      <linearGradient id="tun${k}" x1="0" x2="1"><stop stop-color="#e9d8a4"/><stop offset=".35" stop-color="#fffbe6"/><stop offset=".7" stop-color="#f6e9b8"/><stop offset="1" stop-color="#cdb277"/></linearGradient>
      <linearGradient id="man${k}" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#a884ee"/><stop offset=".5" stop-color="#7c3aed"/><stop offset="1" stop-color="#4b1fa0"/></linearGradient>
      <linearGradient id="our${k}" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#fff0b8"/><stop offset=".5" stop-color="#d9a441"/><stop offset="1" stop-color="#8f6420"/></linearGradient>
      <linearGradient id="some${k}" x1="0" y1="0" x2="0" y2="1"><stop offset=".8" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
      <mask id="m${k}" maskUnits="userSpaceOnUse" x="0" y="0" width="400" height="400"><rect width="400" height="400" fill="${u("some")}"/></mask></defs>
      <g mask="${u("m")}" stroke-linejoin="round" stroke-linecap="round">
      <path d="M160 88C150 40 176 20 203 21 234 22 250 48 243 92 241 118 254 130 262 156 270 182 258 204 246 214 250 190 236 176 226 164L174 162C164 176 152 190 154 216 138 200 134 180 142 156 150 134 162 122 160 88Z" fill="${u("cab")}" stroke="#7d4a14" stroke-width="1.2"/>
      <path d="M232 178C262 186 276 214 284 262 292 312 312 340 330 372 300 372 284 380 262 400L214 400 214 260Z" fill="${u("man")}" stroke="#3b1780" stroke-width="1.2"/>
      <path d="M262 226C270 284 284 330 306 366M246 240C252 300 260 346 270 388" fill="none" stroke="#3b1780" stroke-opacity=".5" stroke-width="2"/>
      <path d="M184 128C186 148 180 158 164 168L200 196 236 168C220 158 214 148 216 128Z" fill="${u("pele")}"/>
      <path d="M185 136C194 148 208 148 215 135L216 144C210 158 192 160 184 148Z" fill="#b87850" opacity=".5"/>
      <path d="M150 172C158 166 166 166 172 166 182 184 192 192 200 196 208 192 218 184 228 166 236 166 244 168 250 174 246 204 238 232 234 254 246 300 262 350 270 400L130 400C140 350 154 300 166 254 160 230 152 204 150 172Z" fill="${u("tun")}" stroke="#9c8046" stroke-width="1.2"/>
      <path d="M172 170C178 196 186 216 194 246M228 170C220 196 210 218 206 246M162 184C168 208 174 228 178 248M184 266C176 310 166 356 160 398M200 266C200 310 198 356 198 398M216 266C224 310 234 356 240 398M172 268C160 312 148 356 142 392M208 266C212 310 218 350 220 398" fill="none" stroke="#a88a4c" stroke-opacity=".55" stroke-width="1.6"/>
      <path d="M150 172C140 188 150 214 170 232 194 254 222 262 244 300 250 318 250 344 246 372 262 350 272 322 268 298 262 264 238 240 214 222 192 206 176 190 172 166Z" fill="${u("man")}" stroke="#3b1780" stroke-width="1.2"/>
      <path d="M158 180C164 204 184 220 206 236 232 254 250 276 256 304M164 176C174 198 196 214 216 230" fill="none" stroke="#d9c6ff" stroke-opacity=".6" stroke-width="1.6"/>
      <path d="M166 250C186 260 214 260 234 250L236 263C214 273 186 273 164 263Z" fill="${u("our")}" stroke="#6f4c16" stroke-width="1"/><circle cx="200" cy="264" r="6.5" fill="#7c3aed" stroke="#fff0b8" stroke-width="2"/>
      <g class="iris-braco"><path d="M246 172C262 176 270 190 276 208 284 222 298 214 310 196 316 188 326 194 321 204 310 228 294 246 276 242 260 236 250 214 242 200Z" fill="${u("braco")}" stroke="#9b6238" stroke-width="1.2"/>
      <path d="M262 190L280 184 285 194 268 201Z" fill="${u("our")}" stroke="#6f4c16" stroke-width=".9"/>
      <g transform="rotate(-24 318 188)"><rect x="288" y="176" width="62" height="19" rx="3" fill="#fff6dc" stroke="#9c8046" stroke-width="1.2"/><rect x="284" y="174" width="7" height="23" rx="3" fill="${u("our")}" stroke="#6f4c16"/><rect x="347" y="174" width="7" height="23" rx="3" fill="${u("our")}" stroke="#6f4c16"/><rect x="315" y="175" width="7" height="21" fill="#7c3aed"/></g>
      <path d="M309 199C306 190 310 182 316 179 320 178 322 182 319 186M316 201C314 192 318 185 323 183 327 182 328 186 326 189M322 202C321 195 325 189 329 188" fill="none" stroke="#f3c7a3" stroke-width="5"/></g>
      <path d="M154 176C138 184 134 208 138 230 142 244 162 246 184 238 188 238 191 236 192 233L186 225C174 226 162 226 158 222 160 208 164 196 166 186Z" fill="${u("braco")}" stroke="#9b6238" stroke-width="1.2"/>
      <path d="M182 226C190 220 200 217 209 217 213 218 212 222 208 223L200 225 211 225C215 226 214 230 210 231L201 231 209 233C212 235 210 238 206 238 198 240 190 240 184 238Z" fill="#f0c19b" stroke="#9b6238" stroke-width="1"/><path d="M137 208L161 210 160 220 138 219Z" fill="${u("our")}" stroke="#6f4c16" stroke-width=".9"/>
      <g class="iris-cabeca">
      <path d="M171 82C170 54 184 42 201 42 219 42 232 55 231 82 231 104 219 134 201 135 183 134 171 104 171 82Z" fill="${u("pele")}" stroke="#a5683f" stroke-width="1"/>
      <path d="M172 92C176 116 188 132 201 135 190 126 180 112 178 92ZM230 92C226 116 214 132 201 135 216 128 223 112 224 92Z" fill="#c98a62" opacity=".38"/>
      <ellipse cx="183" cy="106" rx="7" ry="4.5" fill="#e8846a" opacity=".32"/><ellipse cx="219" cy="106" rx="7" ry="4.5" fill="#e8846a" opacity=".32"/>
      <path d="M177 82C181 77 190 76 195 80M207 80C212 76 221 77 225 82" fill="none" stroke="#8a5420" stroke-width="2.3"/>
      <g class="iris-olhos"><path d="M177.500 91C181 85.500 190 85 194.500 91.500 190 95.500 182 95.500 177.500 91ZM207.500 91.500C212 85 221 85.500 224.500 91 220 95.500 212 95.500 207.500 91.500Z" fill="#fffaf0"/>
      <circle cx="186.500" cy="90.600" r="4.100" fill="#6d3fc4"/><circle cx="215.500" cy="90.600" r="4.100" fill="#6d3fc4"/><circle cx="186.500" cy="90.600" r="2" fill="#1f1140"/><circle cx="215.500" cy="90.600" r="2" fill="#1f1140"/><circle cx="188" cy="89" r="1.200" fill="#fff"/><circle cx="217" cy="89" r="1.200" fill="#fff"/>
      <path d="M176 91C181 84.500 190 84 195.500 91.500M206.500 91.500C212 84 221 84.500 226 91" fill="none" stroke="#4a2a12" stroke-width="1.900"/></g>
      <path d="M199 88C198 98 196 104 195.500 108 198 111 204 111 206.500 108" fill="none" stroke="#b87850" stroke-width="1.500"/>
      <path d="M190.500 118C195 115.500 198.500 115 201 116.500 203.500 115 207 115.500 211.500 118 207 124 195 124 190.500 118Z" fill="#c4574f"/><path d="M190.500 118C196 119.500 206 119.500 211.500 118" fill="none" stroke="#8d3630" stroke-width="1.100"/>
      <path d="M166 100C160 62 172 34 202 32 234 32 244 62 236 102 234 84 228 66 210 56 196 66 176 70 170 84 168 90 168 96 166 100Z" fill="${u("cab")}" stroke="#7d4a14" stroke-width="1.100"/>
      <path d="M210 56C200 46 186 46 176 60M210 56C222 56 232 70 235 90M204 38C190 38 176 48 171 72M214 40C228 46 238 62 238 84" fill="none" stroke="#fbe0a0" stroke-opacity=".75" stroke-width="1.500"/>
      <path d="M168 62C182 46 220 44 236 62L235 68C218 52 186 53 169 69Z" fill="${u("our")}" stroke="#6f4c16" stroke-width=".9"/><path d="M202 36L208 48 202 57 196 48Z" fill="#7c3aed" stroke="#fff0b8" stroke-width="1.500"/><circle cx="183" cy="54" r="2.200" fill="#3f9fb5"/><circle cx="221" cy="54" r="2.200" fill="#d9534a"/>
      <circle cx="171" cy="112" r="3" fill="${u("our")}"/><circle cx="231" cy="112" r="3" fill="${u("our")}"/>
      <path d="M168 92C160 112 166 126 158 142 150 158 154 176 148 194 144 172 146 160 150 146 156 128 154 112 168 92ZM236 92C246 114 238 126 248 144 256 160 252 178 258 196 264 176 260 158 254 146 246 128 250 112 236 92Z" fill="${u("cab")}" stroke="#7d4a14" stroke-width="1"/></g></g>`);
  }

  window.Iris = {
    ARCO,
    /** Figura inteira, com asas e arco. */
    figura() { const k = `i${++serie}`; return `<div class="iris" role="img" aria-label="Íris, a mensageira">${arco()}<div class="iris-voo">${asa("e", k + "e")}${asa("d", k + "d")}${corpo(k)}</div></div>`; },
    /** Só o busto, para o medalhão do Ômega. */
    busto() { return corpo(`i${++serie}`, "140 14 122 122"); },
  };
})();
