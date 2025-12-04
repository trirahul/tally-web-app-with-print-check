from flask import Flask, request, jsonify
from flask_cors import CORS
import requests
import xml.etree.ElementTree as ET
from datetime import datetime
import random

app = Flask(__name__)
CORS(app)

TALLY_URL = "http://localhost:9000"

def get_company_list():
    """Fetch list of companies from TallyPrime"""
    xml_request = '''<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER>
        <VERSION>1</VERSION>
        <TALLYREQUEST>Export</TALLYREQUEST>
        <TYPE>Collection</TYPE>
        <ID>List of Companies</ID>
    </HEADER>
    <BODY>
        <DESC>
            <STATICVARIABLES>
                <SVEXPORTFORMAT>$SysName:XML</SVEXPORTFORMAT>
            </STATICVARIABLES>
            <TDL>
                <TDLMESSAGE>
                    <COLLECTION NAME="List of Companies">
                        <TYPE>Company</TYPE>
                        <FETCH>Name</FETCH>
                    </COLLECTION>
                </TDLMESSAGE>
            </TDL>
        </DESC>
    </BODY>
</ENVELOPE>'''
    
    try:
        response = requests.post(
            TALLY_URL,
            data=xml_request.encode('utf-8'),
            headers={'Content-Type': 'application/xml; charset=utf-8'},
            timeout=5
        )
        
        if response.status_code == 200:
            # Parse XML response
            root = ET.fromstring(response.text)
            companies = []
            
            # Find all company names in the response
            for company in root.findall('.//COMPANY'):
                name_elem = company.find('NAME')
                if name_elem is not None and name_elem.text:
                    companies.append(name_elem.text.strip())
            
            return companies
        return []
    except Exception as e:
        print(f"Error fetching companies: {e}")
        return []

def generate_voucher_number():
    """Generate voucher number in format RS-YY/YY-NNNN"""
    now = datetime.now()
    year = now.year % 100
    next_year = (now.year + 1) % 100
    number = random.randint(1000, 9999)
    return f"RS-{year:02d}/{next_year:02d}-{number}"

def create_retail_sale_xml(voucher_data):
    """Generate XML for Retail Sale voucher matching your exact format"""
    
    company_name = voucher_data.get('companyName', '')
    party_name = voucher_data['partyName']
    customer_name = voucher_data['customerName']
    address = voucher_data.get('address', '')
    phone = voucher_data.get('phone', '')
    date = voucher_data['date']
    items = voucher_data['items']
    
    # Convert date to Tally format
    date_obj = datetime.strptime(date, '%Y-%m-%d')
    tally_date = date_obj.strftime('%Y%m%d')
    
    # Generate voucher number
    voucher_number = generate_voucher_number()
    
    # Calculate totals
    subtotal = 0
    cgst_total = 0
    sgst_total = 0
    
    for item in items:
        qty = float(item['quantity'])
        rate = float(item['rate'])
        gst_rate = float(item['gstRate'])
        
        # Calculate base amount (excluding GST)
        base_amount = (qty * rate) / (1 + gst_rate / 100)
        gst_amount = (qty * rate) - base_amount
        
        subtotal += base_amount
        cgst_total += gst_amount / 2
        sgst_total += gst_amount / 2
    
    total = subtotal + cgst_total + sgst_total
    rounded_total = round(total)
    round_off = rounded_total - total
    
    # Build XML
    envelope = ET.Element('ENVELOPE')
    
    # Header
    header = ET.SubElement(envelope, 'HEADER')
    ET.SubElement(header, 'TALLYREQUEST').text = 'Import Data'
    
    # Body
    body = ET.SubElement(envelope, 'BODY')
    import_data = ET.SubElement(body, 'IMPORTDATA')
    
    # Request Description
    request_desc = ET.SubElement(import_data, 'REQUESTDESC')
    ET.SubElement(request_desc, 'REPORTNAME').text = 'Vouchers'
    static_vars = ET.SubElement(request_desc, 'STATICVARIABLES')
    
    # Set company name if provided
    if company_name:
        ET.SubElement(static_vars, 'SVCURRENTCOMPANY').text = company_name
    else:
        ET.SubElement(static_vars, 'SVCURRENTCOMPANY').text = 'Yes'
    
    # Request Data
    request_data = ET.SubElement(import_data, 'REQUESTDATA')
    
    # Tally Message
    tallymsg = ET.SubElement(request_data, 'TALLYMESSAGE')
    tallymsg.set('xmlns:UDF', 'TallyUDF')
    
    # Voucher
    voucher = ET.SubElement(tallymsg, 'VOUCHER')
    voucher.set('REMOTEID', '')
    voucher.set('VCHKEY', '')
    voucher.set('VCHTYPE', 'Retail Sale')
    voucher.set('ACTION', 'Create')
    voucher.set('OBJVIEW', 'Invoice Voucher View')
    
    # Address
    if address or phone:
        addr_list = ET.SubElement(voucher, 'ADDRESS.LIST')
        addr_list.set('TYPE', 'String')
        if address:
            ET.SubElement(addr_list, 'ADDRESS').text = address
        if phone:
            ET.SubElement(addr_list, 'ADDRESS').text = phone
    
    # Basic Buyer Address
    if address:
        buyer_addr = ET.SubElement(voucher, 'BASICBUYERADDRESS.LIST')
        buyer_addr.set('TYPE', 'String')
        ET.SubElement(buyer_addr, 'BASICBUYERADDRESS').text = address
    
    # Old Audit Entry
    old_audit = ET.SubElement(voucher, 'OLDAUDITENTRYIDS.LIST')
    old_audit.set('TYPE', 'Number')
    ET.SubElement(old_audit, 'OLDAUDITENTRYIDS').text = '-1'
    
    # Voucher Details
    ET.SubElement(voucher, 'DATE').text = tally_date
    ET.SubElement(voucher, 'VCHSTATUSDATE').text = tally_date
    ET.SubElement(voucher, 'GSTREGISTRATIONTYPE').text = 'Unregistered/Consumer'
    ET.SubElement(voucher, 'STATENAME').text = 'Maharashtra'
    ET.SubElement(voucher, 'COUNTRYOFRESIDENCE').text = 'India'
    ET.SubElement(voucher, 'PLACEOFSUPPLY').text = 'Maharashtra'
    ET.SubElement(voucher, 'VOUCHERTYPENAME').text = 'Retail Sale'
    ET.SubElement(voucher, 'PARTYNAME').text = customer_name
    ET.SubElement(voucher, 'PARTYLEDGERNAME').text = party_name
    ET.SubElement(voucher, 'VOUCHERNUMBER').text = voucher_number
    ET.SubElement(voucher, 'BASICBUYERNAME').text = party_name
    ET.SubElement(voucher, 'PARTYMAILINGNAME').text = customer_name
    ET.SubElement(voucher, 'CONSIGNEEMAILINGNAME').text = party_name
    ET.SubElement(voucher, 'CONSIGNEESTATENAME').text = 'Maharashtra'
    ET.SubElement(voucher, 'CONSIGNEECOUNTRYNAME').text = 'India'
    ET.SubElement(voucher, 'BASICBASEPARTYNAME').text = party_name
    ET.SubElement(voucher, 'PERSISTEDVIEW').text = 'Invoice Voucher View'
    ET.SubElement(voucher, 'VCHENTRYMODE').text = 'Item Invoice'
    ET.SubElement(voucher, 'EFFECTIVEDATE').text = tally_date
    
    # Boolean flags
    bool_flags = {
        'DIFFACTUALQTY': 'No', 'ISMSTFROMSYNC': 'No', 'ISDELETED': 'No',
        'ISSECURITYONWHENENTERED': 'No', 'ASORIGINAL': 'No', 'AUDITED': 'No',
        'FORJOBCOSTING': 'No', 'ISOPTIONAL': 'No', 'USEFOREXCISE': 'No',
        'ISFORJOBWORKIN': 'No', 'ALLOWCONSUMPTION': 'No', 'USEFORINTEREST': 'No',
        'USEFORGAINLOSS': 'No', 'USEFORGODOWNTRANSFER': 'No', 'USEFORCOMPOUND': 'No',
        'ISREVERSECHARGEAPPLICABLE': 'No', 'ISINVOICE': 'Yes', 'ISOVERSEASTOURISTTRANS': 'No'
    }
    for key, val in bool_flags.items():
        ET.SubElement(voucher, key).text = val
    
    # Inventory Entries
    for item in items:
        inv_entry = ET.SubElement(voucher, 'ALLINVENTORYENTRIES.LIST')
        
        # IMEI/Serial number if provided
        if item.get('imei'):
            basic_desc = ET.SubElement(inv_entry, 'BASICUSERDESCRIPTION.LIST')
            basic_desc.set('TYPE', 'String')
            ET.SubElement(basic_desc, 'BASICUSERDESCRIPTION').text = item['imei']
        
        qty = float(item['quantity'])
        rate = float(item['rate'])
        gst_rate = float(item['gstRate'])
        
        # Calculate amounts
        base_rate = rate / (1 + gst_rate / 100)
        base_amount = qty * base_rate
        
        ET.SubElement(inv_entry, 'STOCKITEMNAME').text = item['name']
        ET.SubElement(inv_entry, 'ISDEEMEDPOSITIVE').text = 'No'
        ET.SubElement(inv_entry, 'RATE').text = f'{base_rate:.2f}/Pcs'
        ET.SubElement(inv_entry, 'AMOUNT').text = f'{base_amount:.2f}'
        ET.SubElement(inv_entry, 'ACTUALQTY').text = f' {qty:.0f} Pcs'
        ET.SubElement(inv_entry, 'BILLEDQTY').text = f' {qty:.0f} Pcs'
        ET.SubElement(inv_entry, 'INCLVATRATE').text = f'{rate:.2f}/Pcs'
        
        # Batch Allocations
        batch = ET.SubElement(inv_entry, 'BATCHALLOCATIONS.LIST')
        ET.SubElement(batch, 'GODOWNNAME').text = 'Main Location'
        ET.SubElement(batch, 'BATCHNAME').text = 'Primary Batch'
        ET.SubElement(batch, 'DESTINATIONGODOWNNAME').text = 'Main Location'
        ET.SubElement(batch, 'TRACKINGNUMBER').text = voucher_number
        ET.SubElement(batch, 'AMOUNT').text = f'{base_amount:.2f}'
        ET.SubElement(batch, 'ACTUALQTY').text = f' {qty:.0f} Pcs'
        ET.SubElement(batch, 'BILLEDQTY').text = f' {qty:.0f} Pcs'
        ET.SubElement(batch, 'INCLVATRATE').text = f'{rate:.2f}/Pcs'
        
        # Accounting Allocations
        acc_alloc = ET.SubElement(inv_entry, 'ACCOUNTINGALLOCATIONS.LIST')
        ET.SubElement(acc_alloc, 'LEDGERNAME').text = 'SALES GST'
        ET.SubElement(acc_alloc, 'ISDEEMEDPOSITIVE').text = 'No'
        ET.SubElement(acc_alloc, 'AMOUNT').text = f'{base_amount:.2f}'
        
        # GST Rate Details
        gst_half = gst_rate / 2
        rate_details = [
            ('CGST', gst_half),
            ('SGST/UTGST', gst_half),
            ('IGST', gst_rate)
        ]
        for duty_head, rate_val in rate_details:
            rate_detail = ET.SubElement(inv_entry, 'RATEDETAILS.LIST')
            ET.SubElement(rate_detail, 'GSTRATEDUTYHEAD').text = duty_head
            ET.SubElement(rate_detail, 'GSTRATEVALUATIONTYPE').text = 'Based on Value'
            ET.SubElement(rate_detail, 'GSTRATE').text = f' {rate_val:.0f}'
    
    # Ledger Entries - Party Ledger
    party_ledger = ET.SubElement(voucher, 'LEDGERENTRIES.LIST')
    ET.SubElement(party_ledger, 'LEDGERNAME').text = party_name
    ET.SubElement(party_ledger, 'ISDEEMEDPOSITIVE').text = 'Yes'
    ET.SubElement(party_ledger, 'ISPARTYLEDGER').text = 'Yes'
    ET.SubElement(party_ledger, 'AMOUNT').text = f'-{rounded_total:.2f}'
    
    # CGST Ledger
    if cgst_total > 0:
        cgst_ledger = ET.SubElement(voucher, 'LEDGERENTRIES.LIST')
        gst_rate_for_ledger = int(items[0]['gstRate'] / 2)
        ET.SubElement(cgst_ledger, 'LEDGERNAME').text = f'CGST {gst_rate_for_ledger}%'
        ET.SubElement(cgst_ledger, 'METHODTYPE').text = 'GST'
        ET.SubElement(cgst_ledger, 'ISDEEMEDPOSITIVE').text = 'No'
        ET.SubElement(cgst_ledger, 'AMOUNT').text = f'{cgst_total:.2f}'
        ET.SubElement(cgst_ledger, 'VATEXPAMOUNT').text = f'{cgst_total:.2f}'
    
    # SGST Ledger
    if sgst_total > 0:
        sgst_ledger = ET.SubElement(voucher, 'LEDGERENTRIES.LIST')
        gst_rate_for_ledger = int(items[0]['gstRate'] / 2)
        ET.SubElement(sgst_ledger, 'LEDGERNAME').text = f'SGST {gst_rate_for_ledger}%'
        ET.SubElement(sgst_ledger, 'METHODTYPE').text = 'GST'
        ET.SubElement(sgst_ledger, 'ISDEEMEDPOSITIVE').text = 'No'
        ET.SubElement(sgst_ledger, 'AMOUNT').text = f'{sgst_total:.2f}'
        ET.SubElement(sgst_ledger, 'VATEXPAMOUNT').text = f'{sgst_total:.2f}'
    
    # Round Off Ledger
    if abs(round_off) > 0.001:
        round_ledger = ET.SubElement(voucher, 'LEDGERENTRIES.LIST')
        ET.SubElement(round_ledger, 'ROUNDTYPE').text = 'Normal Rounding'
        ET.SubElement(round_ledger, 'LEDGERNAME').text = 'Round Up/Down'
        ET.SubElement(round_ledger, 'METHODTYPE').text = 'As Total Amount Rounding'
        ET.SubElement(round_ledger, 'ISDEEMEDPOSITIVE').text = 'No'
        ET.SubElement(round_ledger, 'ROUNDLIMIT').text = ' 1'
        ET.SubElement(round_ledger, 'AMOUNT').text = f'{round_off:.2f}'
        ET.SubElement(round_ledger, 'VATEXPAMOUNT').text = f'{round_off:.2f}'
    
    # Convert to string
    xml_str = ET.tostring(envelope, encoding='unicode', method='xml')
    return f'<?xml version="1.0" encoding="UTF-8"?>\n{xml_str}', voucher_number

def print_voucher_in_tally(voucher_number, company_name):
    """Send print command to Tally"""
    xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER>
        <VERSION>1</VERSION>
        <TALLYREQUEST>Export</TALLYREQUEST>
        <TYPE>Data</TYPE>
        <ID>Voucher Register</ID>
    </HEADER>
    <BODY>
        <DESC>
            <STATICVARIABLES>
                <SVCURRENTCOMPANY>{company_name}</SVCURRENTCOMPANY>
                <SVFROMDATE TYPE="Date">$$MonthStart:$$Today</SVFROMDATE>
                <SVTODATE TYPE="Date">$$Today</SVTODATE>
            </STATICVARIABLES>
        </DESC>
    </BODY>
</ENVELOPE>'''
    
    try:
        requests.post(TALLY_URL, data=xml.encode('utf-8'),
                     headers={'Content-Type': 'application/xml'}, timeout=10)
    except:
        pass

@app.route('/get-companies', methods=['GET'])
def get_companies():
    """Endpoint to fetch list of companies from Tally"""
    try:
        companies = get_company_list()
        
        if companies:
            return jsonify({
                'success': True,
                'companies': companies,
                'count': len(companies)
            }), 200
        else:
            return jsonify({
                'error': 'No companies found or Tally not connected'
            }), 404
            
    except Exception as e:
        return jsonify({
            'error': f'Error fetching companies: {str(e)}'
        }), 500
        


@app.route('/create-voucher', methods=['POST'])
def create_voucher():
    """Endpoint to create Retail Sale voucher in TallyPrime"""
    try:
        voucher_data = request.json
        
        # Validate
        if not voucher_data.get('companyName'):
            return jsonify({'error': 'Company name is required'}), 400
        
        if not voucher_data.get('partyName'):
            return jsonify({'error': 'Party name is required'}), 400
        
        if not voucher_data.get('customerName'):
            return jsonify({'error': 'Customer name is required'}), 400
        
        if not voucher_data.get('items') or len(voucher_data['items']) == 0:
            return jsonify({'error': 'At least one item is required'}), 400
        
        # Generate XML
        xml_data, voucher_number = create_retail_sale_xml(voucher_data)
        
        # Send to TallyPrime
        response = requests.post(
            TALLY_URL,
            data=xml_data.encode('utf-8'),
            headers={'Content-Type': 'application/xml; charset=utf-8'},
            timeout=10
        )
        
        if response.status_code == 200:
            print_voucher_in_tally(voucher_number, voucher_data.get('companyName', ''))
            return jsonify({
                'success': True,
                'message': 'Retail Sale voucher created successfully',
                'voucherNumber': voucher_number
            }), 200
        else:
            return jsonify({
                'error': f'Tally returned error: {response.text}'
            }), 500
            
    except requests.exceptions.ConnectionError:
        return jsonify({
            'error': 'Cannot connect to TallyPrime. Make sure Tally is running and XML API is enabled on port 9000.'
        }), 500
    except Exception as e:
        return jsonify({
            'error': f'Server error: {str(e)}'
        }), 500

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    try:
        response = requests.get(f'{TALLY_URL}', timeout=2)
        return jsonify({
            'server': 'running',
            'tally': 'connected'
        }), 200
    except:
        return jsonify({
            'server': 'running',
            'tally': 'disconnected'
        }), 200

@app.route('/')
def serve_index():
    with open('index.html', 'r', encoding='utf-8') as f:
        return f.read()


if __name__ == '__main__':
    import socket
    hostname = socket.gethostname()
    local_ip = socket.gethostbyname(hostname)
    
    print(f"\n{'='*60}")
    print(f"TallyPrime Retail Sale Entry Server")
    print(f"{'='*60}")
    print(f"Server running on: http://{local_ip}:5000")
    print(f"Share this URL with mobile users on same WiFi network")
    print(f"\nMake sure:")
    print(f"  1. TallyPrime is running with company open")
    print(f"  2. XML API is enabled (F12 → Connectivity)")
    print(f"  3. Port 9000 is accessible")
    print(f"  4. Stock items and party ledgers exist in Tally")
    print(f"  5. GST ledgers (CGST 9%, SGST 9%, etc.) are created")
    print(f"{'='*60}\n")
    
    app.run(host='0.0.0.0', port=5000, debug=True)