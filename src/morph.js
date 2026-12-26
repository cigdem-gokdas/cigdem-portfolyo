// Pop-up, uçan parçaların toplandığı şekilden doğar: küre, yıldız, çiçek, kitap... büyüyüp pencereye dönüşür.
const { PI, cos, sin, abs, min, max, hypot } = Math;
const kutu = (a, x, y) => min(x / max(1e-6, abs(cos(a))), y / max(1e-6, abs(sin(a))));
/** Merkezden kenara uzaklık; en geniş yeri 1. */
const BICIM = {
  globe: () => 1,
  trophy(a) { const b = PI / 5, u = (((a + PI / 2) % (2 * b)) + 2 * b) % (2 * b), t = u > b ? 2 * b - u : u, ic = 0.5; return (ic * sin(b)) / (sin(t) + ic * sin(b - t)); },
  avatar: (a) => 0.6 + 0.4 * abs(cos(3 * (a + PI / 2))) ** 0.6,
  desk: (a) => kutu(a, 1, 0.66), books: (a) => kutu(a, 1, 0.68), briefcase: (a) => kutu(a, 0.74, 1), blocks: (a) => kutu(a, 0.8, 0.8), mailbox: (a) => kutu(a, 1, 0.64),
};
const PAY = 110;                                             // gölge de görünsün

export class Kabuk {
  /** p: pencere; tur: eşya; x, y: şeklin merkezi (pencerenin içinde, piksel) */
  constructor(p, tur, x, y) {
    Object.assign(this, { p, tur, x, y, w: p.offsetWidth, h: p.offsetHeight, akan: [] });
    this.R = hypot(max(x, this.w - x), max(y, this.h - y));
    this.kenar = [[-PAY, -PAY], [this.w + PAY, -PAY], [this.w + PAY, this.h + PAY], [-PAY, this.h + PAY]];
    this.aci = [...Array.from({ length: 120 }, (_, i) => (i / 120) * 2 * PI), ...this.kenar.map(([a, b]) => (Math.atan2(b - y, a - x) + 2 * PI) % (2 * PI))].sort((a, b) => a - b);
    this.yuzey = document.createElement('div');
    this.yuzey.className = 'yuzey';
    this.yuzey.style.cssText = `left:${x - this.R}px;top:${y - this.R}px;width:${2 * this.R}px;height:${2 * this.R}px`;
    p.prepend(this.yuzey);
  }

  cokgen(r) { return this.yaz((a) => BICIM[this.tur](a) * r); }
  dolu() { const { x, y, w, h } = this; return this.yaz((a) => min((cos(a) > 0 ? w + PAY - x : x + PAY) / max(1e-6, abs(cos(a))), (sin(a) > 0 ? h + PAY - y : y + PAY) / max(1e-6, abs(sin(a))))); }
  yaz(f) { return `polygon(${this.aci.map((a) => { const r = f(a); return `${(this.x + r * cos(a)).toFixed(1)}px ${(this.y + r * sin(a)).toFixed(1)}px`; }).join(',')})`; }
  olcek(r) { return `scale(${(r / this.R).toFixed(4)})`; }

  oyna(oge, kareler, sure, easing) { const a = oge.animate(kareler, { duration: sure, easing, fill: 'forwards' }); this.akan.push(a); return a; }

  /** Şekli r yarıçapına getirir. */
  boy(r, sure = 200) {
    const son = { clipPath: this.cokgen(r) }, yuz = { transform: this.olcek(r) };
    if (!sure) { this.p.style.clipPath = son.clipPath; this.yuzey.style.transform = yuz.transform; return; }
    this.oyna(this.p, [{ clipPath: getComputedStyle(this.p).clipPath }, son], sure, 'cubic-bezier(.3, 1.7, .5, 1)');
    this.oyna(this.yuzey, [{ transform: getComputedStyle(this.yuzey).transform }, yuz], sure, 'cubic-bezier(.3, 1.7, .5, 1)');
  }

  /** Şekil büyür, pencereyi doldurur; yüzeyi solarken yazılar belirir. */
  async buyu(sure = 1050) {
    const { p, yuzey } = this, r = min(this.w, this.h) * 0.46, e = 'cubic-bezier(.45, .05, .3, 1)';
    const son = this.oyna(p, [{ clipPath: getComputedStyle(p).clipPath }, { clipPath: this.cokgen(r), offset: 0.52 }, { clipPath: this.dolu() }], sure, e);
    this.oyna(yuzey, [{ transform: getComputedStyle(yuzey).transform }, { transform: this.olcek(r), offset: 0.52 }, { transform: 'scale(1)' }], sure, e);
    this.oyna(yuzey, [{ opacity: 1 }, { opacity: 1, offset: 0.5 }, { opacity: 0 }], sure, 'linear');
    await son.finished.catch(() => {});
  }

  /** Tersi: pencere yine o şekle döner ve (dx, dy) kadar uçar. */
  async kucul(dx, dy, sure = 620) {
    const { p, yuzey } = this, r = min(this.w, this.h) * 0.4, t = getComputedStyle(p).transform.replace('none', ''), e = 'cubic-bezier(.5, 0, .6, 1)';
    this.oyna(yuzey, [{ opacity: 0, transform: 'scale(1)' }, { opacity: 1, transform: this.olcek(r), offset: 0.45 }, { opacity: 1, transform: this.olcek(9) }], sure, e);
    this.oyna(p, [{ clipPath: this.dolu() }, { clipPath: this.cokgen(r), offset: 0.45 }, { clipPath: this.cokgen(9) }], sure, e);
    await this.oyna(p, [{ transform: t || 'none' }, { transform: t || 'none', offset: 0.35 }, { transform: `translate(${dx}px, ${dy}px) ${t}` }], sure, e).finished.catch(() => {});
  }

  bitir() { this.akan.forEach((a) => a.cancel()); this.akan = []; this.p.style.clipPath = ''; this.yuzey.remove(); }
}
