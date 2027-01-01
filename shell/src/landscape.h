// Il paesaggio: cielo, sole, luna, montagne e mare, disegnati in base all'ora.
// Lo stesso elemento disegna anche la striscia di mare in primo piano (sea: true).
#pragma once
#include <QQuickPaintedItem>

class Landscape : public QQuickPaintedItem
{
    Q_OBJECT
    Q_PROPERTY(qreal hour MEMBER m_hour WRITE setHour NOTIFY changed)
    Q_PROPERTY(QString tint MEMBER m_tint WRITE setTint NOTIFY changed)
    Q_PROPERTY(qreal seaHeight MEMBER m_sea WRITE setSeaHeight NOTIFY changed)
    Q_PROPERTY(bool sea MEMBER m_onlySea WRITE setOnlySea NOTIFY changed)
    Q_PROPERTY(qreal sceneHeight MEMBER m_sceneH WRITE setSceneHeight NOTIFY changed)
    Q_PROPERTY(QColor lineColor READ lineColor NOTIFY changed)
public:
    explicit Landscape(QQuickItem *parent = nullptr);
    void paint(QPainter *p) override;
    void setHour(qreal v) { if (!qFuzzyCompare(m_hour, v)) { m_hour = v; poke(); } }
    void setTint(const QString &v) { if (m_tint != v) { m_tint = v; poke(); } }
    void setSeaHeight(qreal v) { if (m_sea != v) { m_sea = v; poke(); } }
    void setOnlySea(bool v) { if (m_onlySea != v) { m_onlySea = v; poke(); } }
    void setSceneHeight(qreal v) { if (m_sceneH != v) { m_sceneH = v; poke(); } }
    QColor lineColor() const;
Q_SIGNALS:
    void changed();
private:
    void poke() { Q_EMIT changed(); update(); }
    QColor color(int i) const;
    qreal m_hour = 7, m_sea = 44, m_sceneH = 0;
    QString m_tint = QStringLiteral("azzurro");
    bool m_onlySea = false;
};
