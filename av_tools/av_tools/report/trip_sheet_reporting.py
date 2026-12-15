"""Permission-aware Trip Sheet reporting shared by standard Script Reports."""

from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import add_days, flt, get_datetime, getdate

FIELDS = [
	"name", "vehicle", "driver", "driver_name", "external_driver_name",
	"transporter_type", "status", "start_location", "end_location",
	"start_time", "end_time", "start_km", "end_km", "fuel_consumed",
]


def trips(filters=None):
	filters = filters or {}
	frappe.has_permission("Trip Sheet", ptype="read", throw=True)
	conditions = [["docstatus", "<", 2]]
	start, end = filters.get("from_date"), filters.get("to_date")
	if not start or not end:
		frappe.throw(_("From Date and To Date are required."))
	if getdate(start) > getdate(end):
		frappe.throw(_("From Date cannot be after To Date."))
	conditions.extend([
		["start_time", ">=", get_datetime(start)],
		["start_time", "<", get_datetime(add_days(end, 1))],
	])
	for key in ("vehicle", "driver", "transporter_type", "status"):
		if filters.get(key):
			conditions.append([key, "=", filters[key]])
	return frappe.get_list(
		"Trip Sheet", filters=conditions, fields=FIELDS,
		order_by="start_time desc, name asc", limit_page_length=0,
	)


def measures(row):
	# Only completed trips contribute measured distance, fuel or duration.
	distance = fuel = hours = efficiency = None
	if row.status == "Completed":
		if row.start_km is not None and row.end_km is not None:
			if flt(row.end_km) > 0 and 0 <= flt(row.start_km) <= flt(row.end_km):
				distance = flt(row.end_km) - flt(row.start_km)
		if row.fuel_consumed is not None and flt(row.fuel_consumed) > 0:
			fuel = flt(row.fuel_consumed)
		if row.start_time and row.end_time:
			seconds = (get_datetime(row.end_time) - get_datetime(row.start_time)).total_seconds()
			if seconds >= 0:
				hours = seconds / 3600
		if distance is not None and fuel is not None:
			efficiency = distance / fuel
	return dict(distance=distance, fuel=fuel, duration_hours=hours, fuel_efficiency=efficiency)


def column(fieldname, label, fieldtype="Data", options=None, width=130):
	result = dict(fieldname=fieldname, label=_(label), fieldtype=fieldtype, width=width)
	if options:
		result["options"] = options
	return result


def register(filters=None):
	columns = [
		column("name", "Trip Sheet", "Link", "Trip Sheet", 180),
		column("vehicle", "Vehicle", "Link", "Vehicle"),
		column("driver", "Employee Driver", "Link", "Employee"),
		column("driver_name", "Driver Name"), column("external_driver_name", "External Driver"),
		column("transporter_type", "Transporter Type"), column("status", "Status"),
		column("start_location", "Start Location"), column("end_location", "End Location"),
		column("start_time", "Start Time", "Datetime", width=160),
		column("end_time", "End Time", "Datetime", width=160),
		column("start_km", "Start KM", "Float"), column("end_km", "End KM", "Float"),
		column("distance", "Distance (KM)", "Float"), column("fuel", "Fuel (Recorded Units)", "Float", width=170),
		column("duration_hours", "Duration (Hours)", "Float"),
		column("fuel_efficiency", "KM per Fuel Unit", "Float"),
	]
	rows = [dict(row, **measures(row)) for row in trips(filters)]
	return columns, rows


def performance(filters=None, by_driver=False):
	groups = defaultdict(lambda: dict(
		trip_count=0, completed_trips=0, distance=0.0, fuel=0.0,
		efficiency_km=0.0, efficiency_fuel=0.0, duration_hours=0.0, duration_count=0,
		distance_count=0, fuel_count=0,
	))
	for row in trips(filters):
		if by_driver:
			if row.transporter_type == "External Transporter":
				key = ("External Transporter", row.external_driver_name or _("Unspecified"), "")
			else:
				key = ("Internal Transporter", row.driver or _("Unassigned"), row.driver or "")
		else:
			key = (row.vehicle or _("Unassigned"),)
		group = groups[key]
		group["trip_count"] += 1
		if row.status != "Completed":
			continue
		group["completed_trips"] += 1
		m = measures(row)
		if m["distance"] is not None:
			group["distance"] += m["distance"]
			group["distance_count"] += 1
		if m["fuel"] is not None:
			group["fuel"] += m["fuel"]
			group["fuel_count"] += 1
		if m["fuel_efficiency"] is not None:
			group["efficiency_km"] += m["distance"]
			group["efficiency_fuel"] += m["fuel"]
		if m["duration_hours"] is not None:
			group["duration_hours"] += m["duration_hours"]
			group["duration_count"] += 1
	columns = (
		[column("transporter_type", "Transporter Type"), column("driver_identity", "Driver"), column("driver", "Employee", "Link", "Employee")]
		if by_driver else [column("vehicle", "Vehicle", width=160)]
	)
	columns += [
		column("trip_count", "Trips", "Int"), column("completed_trips", "Completed Trips", "Int"),
		column("distance", "Total Distance (KM)", "Float", width=160),
		column("fuel", "Total Fuel (Recorded Units)", "Float", width=190),
		column("fuel_efficiency", "KM per Fuel Unit", "Float"),
		column("average_duration", "Average Hours", "Float"),
		column("distance_count", "Valid Distance Trips", "Int", width=155),
		column("fuel_count", "Valid Fuel Trips", "Int"),
		column("duration_count", "Valid Duration Trips", "Int", width=160),
	]
	data = []
	for key, group in sorted(groups.items()):
		identity = dict(transporter_type=key[0], driver_identity=key[1], driver=key[2]) if by_driver else dict(vehicle=key[0])
		data.append(dict(
			identity, **group,
			fuel_efficiency=group["efficiency_km"] / group["efficiency_fuel"] if group["efficiency_fuel"] else None,
			average_duration=group["duration_hours"] / group["duration_count"] if group["duration_count"] else None,
		))
	return columns, data


def references(filters=None):
	filters = filters or {}
	columns = [
		column("trip_sheet", "Trip Sheet", "Link", "Trip Sheet", 180),
		column("vehicle", "Vehicle", "Link", "Vehicle"),
		column("driver", "Driver", "Link", "Employee"),
		column("status", "Trip Status"), column("start_time", "Trip Start", "Datetime", width=160),
		column("reference_doctype", "Reference Type", "Link", "DocType", 160),
		column("reference_document", "Reference Document", "Dynamic Link", "reference_doctype", 190),
		column("part_name", "Part Name"), column("note", "Note", width=220),
	]
	data = []
	allowed = {"Purchase Order", "Delivery Note", "Purchase Receipt", "Purchase Invoice", "Sales Order", "Stock Entry"}
	for row in trips(filters):
		doc = frappe.get_doc("Trip Sheet", row.name)
		doc.check_permission("read")
		for ref in doc.trip_sheet_reference:
			if ref.reference_doctype not in allowed or not ref.reference_document:
				continue
			if filters.get("reference_doctype") and filters["reference_doctype"] != ref.reference_doctype:
				continue
			if filters.get("reference_document") and filters["reference_document"] != ref.reference_document:
				continue
			if not frappe.db.exists(ref.reference_doctype, ref.reference_document):
				continue
			if not frappe.has_permission(ref.reference_doctype, ptype="read", doc=ref.reference_document):
				continue
			data.append(dict(
				trip_sheet=row.name, vehicle=row.vehicle, driver=row.driver, status=row.status,
				start_time=row.start_time, reference_doctype=ref.reference_doctype,
				reference_document=ref.reference_document, part_name=ref.part_name, note=ref.note,
			))
	return columns, data
