from av_tools.pdf_optimizer.analytics import rows


def execute(filters=None):
	columns = [
		{"fieldname": "file_url", "label": "File URL", "fieldtype": "Data", "width": 320},
		{"fieldname": "status", "label": "Status", "fieldtype": "Data", "width": 110},
		{"fieldname": "original_bytes", "label": "Original Bytes", "fieldtype": "Int", "width": 140},
		{"fieldname": "current_bytes", "label": "Current Bytes", "fieldtype": "Int", "width": 140},
		{"fieldname": "saved_bytes", "label": "Saved Bytes", "fieldtype": "Int", "width": 140},
	]
	data = rows()
	for row in data:
		row.status = row.status or "Pending"
		row.original_bytes = max(row.original_bytes or 0, row.current_bytes or 0)
		row.saved_bytes = row.original_bytes - (row.current_bytes or 0)
	if filters and filters.get("status"):
		data = [row for row in data if row.status == filters["status"]]
	return columns, data
