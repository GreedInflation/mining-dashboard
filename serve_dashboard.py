#!/usr/bin/env python3
"""
Bitcoin Mining Dashboard Server
Serves the dashboard HTML and proxies AxeOS API requests to avoid CORS issues.
"""

from flask import Flask, send_file, request, jsonify
import requests
import os
import sys

app = Flask(__name__)

# Get the directory where this script/executable is located
# When running as PyInstaller executable, use the temporary folder
def get_resource_path(relative_path):
    """Get absolute path to resource, works for dev and for PyInstaller"""
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)

DASHBOARD_PATH = get_resource_path('mining_dashboard.html')


@app.route('/')
def serve_dashboard():
    """Serve the main dashboard HTML file"""
    return send_file(DASHBOARD_PATH)


@app.route('/proxy/<path:miner_path>', methods=['GET', 'POST', 'PUT', 'DELETE'])
def proxy_request(miner_path):
    """
    Proxy requests to miner hardware to avoid CORS issues.
    Format: /proxy/192.168.1.100/api/system/info -> http://192.168.1.100/api/system/info
    """
    # Extract the miner IP and the actual path
    parts = miner_path.split('/', 1)
    if len(parts) < 2:
        return jsonify({'error': 'Invalid proxy path format'}), 400

    miner_ip = parts[0]
    api_path = '/' + parts[1] if len(parts) > 1 else '/'

    # Build the target URL
    target_url = f'http://{miner_ip}{api_path}'

    try:
        # Forward the request to the miner
        response = requests.request(
            method=request.method,
            url=target_url,
            headers={key: value for key, value in request.headers if key.lower() != 'host'},
            data=request.get_data(),
            params=request.args,
            timeout=5,
            allow_redirects=False
        )

        # Return the response from the miner
        return (response.content, response.status_code, response.headers.items())

    except requests.exceptions.Timeout:
        return jsonify({'error': 'Connection timeout - miner not responding'}), 504
    except requests.exceptions.ConnectionError:
        return jsonify({'error': f'Cannot connect to {miner_ip} - check IP address and network'}), 502
    except Exception as e:
        return jsonify({'error': f'Proxy error: {str(e)}'}), 500


@app.route('/api/pool-data')
def pool_data():
    """Fetch data from Braiins Pool API for both miners."""
    token1 = request.headers.get('X-Token-1', '')
    token2 = request.headers.get('X-Token-2', '')
    result = {}

    for key, token in [('miner1', token1), ('miner2', token2)]:
        if not token:
            continue
        try:
            profile_r = requests.get(
                'https://pool.braiins.com/accounts/profile/json/btc/',
                headers={'SlushPool-Auth-Token': token},
                timeout=10
            )
            workers_r = requests.get(
                'https://pool.braiins.com/accounts/workers/json/btc/',
                headers={'SlushPool-Auth-Token': token},
                timeout=10
            )
            result[key] = {
                'profile': profile_r.json(),
                'workers': workers_r.json()
            }
        except Exception as e:
            result[key] = {'error': str(e)}

    return jsonify(result)


@app.after_request
def add_cors_headers(response):
    """Add CORS headers to all responses"""
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type'
    return response


if __name__ == '__main__':
    print("=" * 60)
    print("Bitcoin Mining Dashboard Server")
    print("=" * 60)
    print(f"\nServing dashboard from: {DASHBOARD_PATH}")
    print("\n>> Open your browser and go to:")
    print("\n    http://localhost:5000")
    print("\n" + "=" * 60)

    # Check if dashboard file exists
    if not os.path.exists(DASHBOARD_PATH):
        print(f"\n! WARNING: Dashboard file not found at {DASHBOARD_PATH}")
        print("Make sure mining_dashboard.html is in the same directory as this script.\n")

    app.run(host='0.0.0.0', port=5000, debug=False)
