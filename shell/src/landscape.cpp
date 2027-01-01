#include "landscape.h"
#include "palette.h"
#include <QPainter>
#include <QPainterPath>
#include <algorithm>
#include <cmath>

Landscape::Landscape(QQuickItem *parent) : QQuickPaintedItem(parent)
{
    setAntialiasing(true);
    connect(this, &QQuickItem::widthChanged, this, [this] { update(); });
    connect(this, &QQuickItem::heightChanged, this, [this] { update(); });
}

QColor Landscape::color(int i) const
{
    const Key *k = m_tint == QLatin1String("viola") ? viola : m_tint == QLatin1String("grafite") ? grafite : azzurro;
    const qreal h = std::clamp(m_hour, 0.0, 24.0);
    int n = 0;
    while (n < 5 && h > k[n + 1].hour) {
        ++n;
    }
    const qreal t = (h - k[n].hour) / (k[n + 1].hour - k[n].hour);
    const QColor a = QColor::fromRgb(k[n].c[i]), b = QColor::fromRgb(k[n + 1].c[i]);
    return QColor::fromRgbF(a.redF() + (b.redF() - a.redF()) * t, a.greenF() + (b.greenF() - a.greenF()) * t, a.blueF() + (b.blueF() - a.blueF()) * t);
}

QColor Landscape::lineColor() const
{
    const QColor c = color(2);
    return QColor::fromRgbF(c.redF() * .55 + .45, c.greenF() * .55 + .45, c.blueF() * .55 + .45);
}

static QPainterPath ridge(qreal w, qreal base, qreal amp, qreal seed)
{
    QPainterPath p(QPointF(0, base));
    for (int i = 0; i <= 120; ++i) {
        const qreal x = i / 120.0, e = std::pow(std::abs(x - .5) * 2, 1.7);
        p.lineTo(x * w, base - amp * e * (.72 + .28 * std::sin(x * 17 + seed)) - amp * .1 * (1 + std::sin(x * 29 + seed * 2)) * std::min(1.0, e * 4));
    }
    p.lineTo(w, base);
    p.closeSubpath();
    return p;
}

static qreal noise(int n)
{
    const qreal v = std::sin(n * 127.1) * 43758.5453;
    return v - std::floor(v);
}

void Landscape::paint(QPainter *p)
{
    const qreal w = width(), full = m_onlySea ? m_sceneH : height();
    const qreal hz = full - m_sea;                       // la linea dell'orizzonte
    const qreal a = std::min(hz, w * .95);
    const qreal day = (m_hour - 6) / 13.5;
    const qreal up = std::sin(M_PI * std::clamp(day, -.12, 1.12));
    const qreal sx = w * (.5 + (day - .5) * .16), sy = hz + a * .17 - up * a * .68;
    const QColor sun(0xff, 0xde, 0x59);
    p->setRenderHint(QPainter::Antialiasing);
    p->setPen(Qt::NoPen);
    if (m_onlySea) {
        p->translate(0, height() - m_sea - hz);
    } else {
        QLinearGradient sky(0, 0, 0, hz);
        sky.setColorAt(0, color(0));
        sky.setColorAt(.55, color(1));
        sky.setColorAt(1, color(2));
        p->fillRect(QRectF(0, 0, w, hz + 1), sky);
        const qreal night = std::clamp(day < .5 ? (6.5 - m_hour) / 1.5 : (m_hour - 19) / 1.5, 0.0, 1.0);
        if (night > 0) {
            p->setOpacity(night * .8);
            p->setBrush(Qt::white);
            for (int i = 0; i < 90; ++i) {
                const qreal r = (.6 + noise(i + 7) * 1.1) * hz / 740;
                p->drawEllipse(QPointF(noise(i + 1) * w, noise(i + 91) * .62 * hz + 30), r, r);
            }
            p->setOpacity(night);
            p->setBrush(QColor(0xf4, 0xec, 0xff));
            p->drawEllipse(QPointF(w * .74, hz * .2), a * .07, a * .07);
            p->setOpacity(1);
        }
        if (day >= -.12 && day <= 1.12) {
            p->setClipRect(QRectF(0, 0, w, hz));
            QRadialGradient halo(sx, sy, a * .75);
            QColor h = sun;
            h.setAlphaF(.6);
            halo.setColorAt(.3, h);
            h.setAlphaF(0);
            halo.setColorAt(1, h);
            p->setBrush(halo);
            p->drawEllipse(QPointF(sx, sy), a * .75, a * .75);
            p->setBrush(sun);
            p->drawEllipse(QPointF(sx, sy), a * .27, a * .27);
            p->setClipping(false);
        }
        p->setBrush(color(3));
        p->drawPath(ridge(w, hz, a * .52, 1));
        p->setBrush(color(4));
        p->drawPath(ridge(w, hz, a * .34, 3.4));
        p->setBrush(color(5));
        p->drawPath(ridge(w, hz, a * .19, 5.2));
    }
    QLinearGradient water(0, hz, 0, full);
    water.setColorAt(0, color(6));
    water.setColorAt(1, color(7));
    p->fillRect(QRectF(0, hz, w, m_sea), water);
    QColor r = sun;
    r.setAlphaF(std::clamp(up * 2, 0.0, .75));
    p->setBrush(r);
    for (int i = 0; i < 4; ++i) {
        const qreal hw = a * (.24 - i * .045), step = m_sea / 5.2;
        p->drawRoundedRect(QRectF(sx - hw, hz + step * (.8 + i), hw * 2, step * .36), step * .18, step * .18);
    }
}
