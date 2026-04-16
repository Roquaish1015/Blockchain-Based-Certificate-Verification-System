from flask import Flask, request, jsonify
from flask_restful import Api, Resource
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from web3 import Web3
import os, json
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
CORS(app)
api = Api(app)

# ---------- DATABASE ----------
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DB_URI")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

# ---------- BLOCKCHAIN ----------
w3 = Web3(Web3.HTTPProvider(os.getenv("BLOCKCHAIN_URL")))
contract_address = os.getenv("CONTRACT_ADDRESS")

with open("CertificateContractABI.json") as f:
    contract_abi = json.load(f)

contract = w3.eth.contract(address=contract_address, abi=contract_abi)
account = w3.eth.account.from_key(os.getenv("PRIVATE_KEY"))

# ---------- MODEL ----------
class Certificate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_name = db.Column(db.String(100))
    course = db.Column(db.String(100))
    certificate_hash = db.Column(db.String(256))

# ---------- ISSUE ----------
class IssueCertificate(Resource):
    def post(self):
        data = request.json

        tx = contract.functions.issueCertificate(
            data["student_name"],
            data["course"],
            data["hash"]
        ).build_transaction({
            "from": account.address,
            "nonce": w3.eth.get_transaction_count(account.address),
            "gas": 2000000,
            "gasPrice": w3.to_wei("20", "gwei")
        })

        signed_tx = w3.eth.account.sign_transaction(
            tx, private_key=os.getenv("PRIVATE_KEY")
        )
        tx_hash = w3.eth.send_raw_transaction(signed_tx.raw_transaction)

        cert = Certificate(
            student_name=data["student_name"],
            course=data["course"],
            certificate_hash=data["hash"]
        )
        db.session.add(cert)
        db.session.commit()

        return {"tx_hash": tx_hash.hex()}

# ---------- VERIFY ----------
class VerifyCertificate(Resource):
    def get(self, cert_hash):
        result = contract.functions.verifyCertificate(cert_hash).call()
        return {"valid": result}

api.add_resource(IssueCertificate, "/issue")
api.add_resource(VerifyCertificate, "/verify/<string:cert_hash>")

# ---------- RUN ----------
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)