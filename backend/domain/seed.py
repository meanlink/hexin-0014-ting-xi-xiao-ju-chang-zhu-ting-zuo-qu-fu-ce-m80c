from domain.reference_sweeps import sweeps


def seed(conn):
    conn.execute("INSERT INTO auditoriums(code,title) VALUES ('willow','柳岸小剧场') ON CONFLICT DO NOTHING")
    conn.execute("INSERT INTO layouts VALUES ('willow',1,'常驻折叠席，前后两道通道') ON CONFLICT DO NOTHING")
    for zone, seats in (("front", 18), ("wing", 6), ("rear", 12)):
        conn.execute("INSERT INTO seating_zones VALUES ('willow',%s,%s) ON CONFLICT DO NOTHING", (zone, seats))
    for meter_ref, zone, kind, a, b, c, d, noise in sweeps():
        conn.execute(
            """INSERT INTO loop_readings
               (room_code,revision,meter_ref,zone,kind,hz100,hz500,hz1000,hz5000,noise)
               VALUES ('willow',1,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
            (meter_ref, zone, kind, a, b, c, d, noise),
        )
