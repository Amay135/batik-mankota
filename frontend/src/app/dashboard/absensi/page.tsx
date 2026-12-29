import type { Metadata } from "next";

import { MonitoringAbsensi } from "@/components/dasbor/monitoring-absensi";

export const metadata: Metadata = { title: "Monitoring Absensi" };

export default function HalamanMonitoringAbsensi() {
  return <MonitoringAbsensi />;
}
