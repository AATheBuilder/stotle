import ssl, socket, datetime

ctx = ssl.create_default_context()
sock = socket.socket()
sock.connect(('tickblaze.com', 443))
s = ctx.wrap_socket(sock, server_hostname='tickblaze.com')
cert = s.getpeercert()

print('Subject:', dict(x[0] for x in cert['subject']))
print('Issuer:', dict(x[0] for x in cert['issuer']))
san = [v for k,v in cert.get('subjectAltName', []) if k=='DNS']
print('SANs:', ', '.join(san))

not_after = datetime.datetime.strptime(cert['notAfter'], '%b %d %H:%M:%S %Y %Z')
days_left = (not_after - datetime.datetime.utcnow()).days
print(f'Expires: {cert["notAfter"]} ({days_left} days left)')