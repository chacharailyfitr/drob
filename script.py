import hashlib
import time
import random
import json
import copy
from typing import List, Dict, Optional, Any

from pydantic import BaseModel, Field
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives import serialization
from cryptography.exceptions import InvalidSignature

# --- Configuration Constants ---
INITIAL_STAKE = 100
TOTAL_VALIDATORS = 10
CONSENSUS_THRESHOLD = 2/3  # 2/3 of total stake required for consensus
BLOCK_REWARD = 10 # Reward for a successful block proposer

# --- Data Models using Pydantic for validation ---

class Transaction(BaseModel):
    """Represents a single transaction in the network."""
    sender: str
    recipient: str
    amount: float

class Block(BaseModel):
    """Represents a block in the blockchain."""
    index: int
    timestamp: float
    transactions: List[Transaction]
    previous_hash: str
    proposer_address: str
    # Signatures are stored as a dictionary of {validator_address: signature_hex}
    signatures: Dict[str, str] = Field(default_factory=dict)

    def calculate_hash(self) -> str:
        """
        Calculates the SHA-256 hash of the block.
        Signatures are excluded from the hash calculation to allow them to be added after the hash is determined.
        """
        block_dict = self.model_dump(exclude={'signatures'})
        # Sort the dictionary to ensure consistent hash calculation
        block_string = json.dumps(block_dict, sort_keys=True).encode()
        return hashlib.sha256(block_string).hexdigest()

# --- Core Blockchain Components ---

class ValidatorNode:
    """
    Simulates a single validator node in the Proof-of-Stake network.
    Each node has its own stake, cryptographic key pair, and a local copy of the blockchain.
    """
    def __init__(self, node_id: int, initial_stake: float):
        """
        Initializes a validator node.
        Args:
            node_id (int): A unique identifier for the node.
            initial_stake (float): The initial amount of stake for this node.
        """
        self.node_id = node_id
        self.stake = initial_stake
        self.is_online = True
        self._private_key = ec.generate_private_key(ec.SECP256R1())
        self.address = self._get_address_from_public_key()
        self.blockchain: Optional[Blockchain] = None # Will be assigned by the simulation environment

    def _get_address_from_public_key(self) -> str:
        """
        Generates a readable address from the node's public key.
        """
        public_key_bytes = self._private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
        return hashlib.sha256(public_key_bytes).hexdigest()

    def sign(self, data: bytes) -> bytes:
        """
        Signs a piece of data with the node's private key.
        Args:
            data (bytes): The data to be signed.
        Returns:
            bytes: The signature.
        """
        return self._private_key.sign(data, ec.ECDSA(hashes.SHA256()))

    @staticmethod
    def verify_signature(public_key_pem: bytes, signature: bytes, data: bytes) -> bool:
        """
        Verifies a signature using the corresponding public key.
        Args:
            public_key_pem (bytes): The public key in PEM format.
            signature (bytes): The signature to verify.
            data (bytes): The original data that was signed.
        Returns:
            bool: True if the signature is valid, False otherwise.
        """
        try:
            public_key = serialization.load_pem_public_key(public_key_pem)
            public_key.verify(signature, data, ec.ECDSA(hashes.SHA256()))
            return True
        except InvalidSignature:
            return False

    def propose_block(self, index: int, transactions: List[Transaction], previous_hash: str) -> Block:
        """
        Creates and signs a new block to be proposed to the network.
        Args:
            index (int): The index of the new block.
            transactions (List[Transaction]): Transactions to include in the block.
            previous_hash (str): The hash of the previous block in the chain.
        Returns:
            Block: The newly created and signed block.
        """
        if not self.is_online:
            raise Exception(f"Node {self.node_id} is offline and cannot propose a block.")

        block = Block(
            index=index,
            timestamp=time.time(),
            transactions=transactions,
            previous_hash=previous_hash,
            proposer_address=self.address,
        )
        
        # The proposer's own signature is the first one.
        block_hash = block.calculate_hash()
        signature = self.sign(block_hash.encode())
        block.signatures[self.address] = signature.hex()
        
        print(f"Node {self.node_id} (Address: {self.address[:8]}...) proposed Block {block.index} with hash {block_hash[:8]}...")
        return block

    def validate_and_vote(self, block: Block) -> Optional[str]:
        """
        Validates a received block and, if valid, casts a vote by signing its hash.
        Args:
            block (Block): The block to validate.
        Returns:
            Optional[str]: The signature (as a hex string) if the block is valid, otherwise None.
        """
        if not self.is_online:
            return None
        
        last_block_local = self.blockchain.get_last_block()
        # Basic validation checks
        if block.index != last_block_local.index + 1:
            print(f"Node {self.node_id} REJECTS Block {block.index}: Invalid index.")
            return None
        if block.previous_hash != last_block_local.calculate_hash():
            print(f"Node {self.node_id} REJECTS Block {block.index}: Invalid previous hash.")
            return None
        
        # In a real system, we would validate each transaction here.
        # For this simulation, we assume transactions are valid.
        
        block_hash = block.calculate_hash()
        signature = self.sign(block_hash.encode())
        print(f"  -> Node {self.node_id} validates and votes for Block {block.index}")
        return signature.hex()

    def update_stake(self, amount: float):
        """
        Increases or decreases the node's stake. Stake cannot be negative.
        Args:
            amount (float): The amount to add (positive) or remove (negative).
        """
        self.stake = max(0, self.stake + amount)


class Blockchain:
    """
    Manages the chain of blocks for a single node.
    In a real distributed system, each node would have its own instance of this class.
    """
    def __init__(self):
        self.chain: List[Block] = []

    def get_last_block(self) -> Block:
        """
        Returns the most recent block in the chain.
        """
        return self.chain[-1]

    def add_block(self, block: Block):
        """
        Adds a new block to the local chain.
        Args:
            block (Block): The block to be added.
        """
        self.chain.append(block)

# --- Consensus and Simulation Logic ---

class PoSConsensus:
    """
    Manages the Proof-of-Stake consensus mechanism.
    It selects proposers and orchestrates voting rounds.
    """
    def __init__(self, validators: List[ValidatorNode]):
        """
        Initializes the consensus engine.
        Args:
            validators (List[ValidatorNode]): A list of all validator nodes in the network.
        """
        self.validators = validators

    def _get_online_validators(self) -> List[ValidatorNode]:
        """
        Filters the list of validators to only include those that are online.
        """
        return [v for v in self.validators if v.is_online]

    def select_proposer(self) -> Optional[ValidatorNode]:
        """
        Selects a block proposer for the next round based on their stake.
        Validators with higher stake have a higher chance of being selected.
        Returns:
            Optional[ValidatorNode]: The selected validator node, or None if no nodes are online.
        """
        online_validators = self._get_online_validators()
        if not online_validators:
            return None
        
        stakes = [v.stake for v in online_validators]
        total_stake = sum(stakes)
        
        if total_stake == 0:
            # Edge case: if all online validators have 0 stake, select one at random
            return random.choice(online_validators)

        # Weighted random selection
        return random.choices(online_validators, weights=stakes, k=1)[0]


class Simulation:
    """
    Main class to set up and run the PoS network simulation.
    """
    def __init__(self, num_validators: int, initial_stake: float):
        """
        Args:
            num_validators (int): The number of validators to create in the network.
            initial_stake (float): The initial stake for each validator.
        """
        self.validators = self._setup_network(num_validators, initial_stake)
        self.consensus = PoSConsensus(self.validators)
        self._create_genesis_block()
        self.pending_transactions: List[Transaction] = []

    def _setup_network(self, num_validators: int, initial_stake: float) -> List[ValidatorNode]:
        """
        Creates and initializes the validator nodes.
        """
        print(f"--- Setting up network with {num_validators} validators ---")
        return [ValidatorNode(node_id=i, initial_stake=initial_stake) for i in range(num_validators)]

    def _create_genesis_block(self):
        """
        Creates the first block in the blockchain and distributes it to all nodes.
        """
        print("--- Creating Genesis Block ---")
        genesis_block = Block(
            index=0,
            timestamp=time.time(),
            transactions=[],
            previous_hash="0" * 64,
            proposer_address="network_genesis"
        )
        # All nodes start with the same genesis block
        for v in self.validators:
            v.blockchain = Blockchain()
            v.blockchain.add_block(copy.deepcopy(genesis_block))

    def _generate_mock_transactions(self, count: int):
        """
        Generates random transactions to be included in the next block.
        """
        self.pending_transactions.clear()
        for _ in range(count):
            sender = random.choice(self.validators)
            recipient = random.choice(self.validators)
            if sender.node_id != recipient.node_id:
                tx = Transaction(sender=sender.address, recipient=recipient.address, amount=random.uniform(1.0, 50.0))
                self.pending_transactions.append(tx)

    def run_consensus_round(self):
        """
        Simulates a single round of consensus: proposer selection, block proposal, voting, and finalization.
        """
        # 1. Select Proposer
        proposer = self.consensus.select_proposer()
        if not proposer:
            print("CONSENSUS FAILED: No online validators to propose a block.")
            return
        
        print(f"\n--- Round {self.validators[0].blockchain.get_last_block().index + 1}: Proposer is Node {proposer.node_id} ---")
        
        # 2. Propose Block
        last_block = proposer.blockchain.get_last_block()
        self._generate_mock_transactions(random.randint(2,5))
        try:
            new_block = proposer.propose_block(
                index=last_block.index + 1, 
                transactions=self.pending_transactions, 
                previous_hash=last_block.calculate_hash()
            )
        except Exception as e:
            print(f"CONSENSUS FAILED: Proposer failed to create block. Reason: {e}")
            return
        
        # 3. Broadcast Block and Collect Votes
        print("Broadcasting block to network for validation...")
        total_stake_voted = 0
        online_validators = self.consensus._get_online_validators()

        for validator in online_validators:
            # Proposer does not vote again
            if validator.node_id == proposer.node_id:
                total_stake_voted += validator.stake
                continue
            
            # Other validators validate and vote
            vote_signature = validator.validate_and_vote(new_block)
            if vote_signature:
                new_block.signatures[validator.address] = vote_signature
                total_stake_voted += validator.stake

        # 4. Check for Consensus
        total_network_stake = sum(v.stake for v in online_validators)
        stake_ratio = total_stake_voted / total_network_stake if total_network_stake > 0 else 0

        print(f"Consensus check: {total_stake_voted:.2f}/{total_network_stake:.2f} ({stake_ratio:.2%}) of online stake voted. Required: {CONSENSUS_THRESHOLD:.2%}")

        if stake_ratio >= CONSENSUS_THRESHOLD:
            # 5. Finalize and Add Block to Chains
            print(f"CONSENSUS REACHED: Block {new_block.index} is finalized.")
            for v in self.validators:
                if v.is_online:
                    # In a real network, this would require logic to handle forks.
                    # Here we assume the happy path where everyone accepts the valid block.
                    v.blockchain.add_block(copy.deepcopy(new_block))
            
            # Reward the proposer
            proposer.update_stake(BLOCK_REWARD)
            print(f"Proposer Node {proposer.node_id} rewarded with {BLOCK_REWARD}. New stake: {proposer.stake:.2f}")
        else:
            print(f"CONSENSUS FAILED: Not enough stake voted for Block {new_block.index}. Block is discarded.")

    def run_simulation(self, num_rounds: int):
        """
        Runs the full simulation for a specified number of consensus rounds.
        """
        print("===========================================")
        print("=== Starting PoS Blockchain Simulation ====")
        print("===========================================")

        for i in range(num_rounds):
            # Introduce some network dynamism
            if i > 0 and i % 5 == 0:
                node_to_toggle = random.choice(self.validators)
                if node_to_toggle.is_online:
                    print(f"\n*** Network Event: Node {node_to_toggle.node_id} is going offline. ***")
                    node_to_toggle.is_online = False
                else:
                    print(f"\n*** Network Event: Node {node_to_toggle.node_id} is coming back online. ***")
                    node_to_toggle.is_online = True
            
            self.run_consensus_round()
            time.sleep(1) # Pause for readability

        print("\n===========================================")
        print("====== Simulation Finished ==============")
        print("===========================================")
        self.print_final_state()

    def print_final_state(self):
        """
        Prints the final state of the blockchain and validator stakes.
        """
        print("\n--- Final Blockchain State ---")
        # Assuming all online nodes have the same chain
        final_chain = next((v.blockchain.chain for v in self.validators if v.is_online), None)
        if final_chain:
            for block in final_chain:
                print(f"  Block {block.index} | Proposer: {block.proposer_address[:10]}... | Hash: {block.calculate_hash()[:10]}... | Txs: {len(block.transactions)}")
        
        print("\n--- Final Validator Stakes ---")
        for v in sorted(self.validators, key=lambda n: n.stake, reverse=True):
            status = "Online" if v.is_online else "Offline"
            print(f"  Node {v.node_id}: Stake = {v.stake:.2f} ({status})")

# --- Main Execution ---

if __name__ == "__main__":
    # Create and run the simulation
    simulation = Simulation(num_validators=TOTAL_VALIDATORS, initial_stake=INITIAL_STAKE)
    simulation.run_simulation(num_rounds=15)

# @-internal-utility-start
def get_config_value_6309(key: str):
    """Reads a value from a simple key-value config. Added on 2025-10-30 12:45:02"""
    with open('config.ini', 'r') as f:
        for line in f:
            if line.startswith(key):
                return line.split('=')[1].strip()
    return None
# @-internal-utility-end

