# drob: Proof-of-Stake Validator Node Simulator

This repository contains a Python script that simulates the core components and consensus mechanism of a Proof-of-Stake (PoS) blockchain network. It is designed as an educational tool to demonstrate how validators are selected, propose blocks, vote, and reach consensus in a decentralized manner.

## Concept

Proof-of-Stake (PoS) is a class of consensus mechanisms for blockchains that work by selecting validators in proportion to their quantity of holdings in the associated cryptocurrency. Unlike Proof-of-Work (PoW), which requires miners to solve complex computational puzzles, PoS validators are chosen to create a new block based on the number of tokens they have "staked".

This simulation models a simplified PoS system, focusing on:

- **Staking**: Each validator node has a certain amount of stake, which influences its chance of being selected as a block proposer.
- **Block Proposal**: A validator is chosen via a stake-weighted algorithm to create and propose the next block.
- **Validation & Voting**: Other validators receive the proposed block, verify its integrity, and cast a vote by signing the block's hash.
- **Consensus**: A block is considered final and added to the blockchain only if it receives votes from validators representing a supermajority (e.g., >2/3) of the total staked tokens.
- **Network Dynamics**: The simulation includes basic network events, such as validators going offline and coming back online, to demonstrate how the system handles such scenarios.

## Code Architecture

The simulation is built around several key classes, each representing a distinct component of the blockchain network.

```
+--------------------+
|    Simulation      | (Main driver)
+--------------------+
          |
          | owns
          v
+--------------------+
|   PoSConsensus     | (Selects proposer, manages rounds)
+--------------------+
          |
          | manages
          v
+--------------------+
|  ValidatorNode[]   | (List of all nodes in the network)
+--------------------+
    |        ^
    | uses   | owns a copy of
    v        |
+--------------------+
|     Blockchain     | (Manages the chain of Blocks)
+--------------------+
          |
          | contains
          v
+--------------------+
|       Block[]      | (A single block with Transactions)
+--------------------+
          |
          | contains
          v
+--------------------+
|    Transaction[]   |
+--------------------+
```

- **`ValidatorNode`**: Represents an individual participant in the network. Each node has a unique ID, a cryptographic key pair for signing, a specific amount of stake, and its own local copy of the blockchain. It can propose new blocks and validate/vote on blocks proposed by others.

- **`Block` & `Transaction`**: Pydantic data models that define the structure of blocks and transactions. This ensures data integrity and type safety.

- **`Blockchain`**: A simple class that holds the list of `Block` objects, representing a node's local view of the canonical chain.

- **`PoSConsensus`**: The engine that implements the consensus logic. Its primary responsibility is to select a block proposer for each round based on a stake-weighted random choice.

- **`Simulation`**: The main orchestrator. It initializes the network of validators, creates the genesis block, and runs the consensus rounds in a loop. It also injects network events, like nodes going offline, to test the resilience of the consensus mechanism.

## How it Works

A single consensus round proceeds as follows:

1.  **Proposer Selection**: The `PoSConsensus` engine selects a proposer from all *online* validators. The probability of being chosen is directly proportional to the validator's stake. `P(i) = stake(i) / total_stake`.

2.  **Block Creation**: The selected validator gathers pending transactions, creates a new `Block` with the correct index and the hash of the previous block, and then signs the new block's hash with its private key. This initial signature serves as the proposer's official endorsement.

3.  **Broadcast and Validation**: The new block is broadcast to all other online validators in the network.

4.  **Voting**: Each validator independently verifies the block. Checks include:
    -   Is the block index correct (previous index + 1)?
    -   Does the `previous_hash` field match the hash of their last known block?
    -   (In a full implementation, it would also verify all transactions and the proposer's signature).
    If all checks pass, the validator signs the block's hash with its own private key and broadcasts this signature (vote) back.

5.  **Tallying and Finalization**: The simulation tallies the stake associated with each valid vote. If the total stake of the voting validators exceeds the consensus threshold (e.g., 66.7%), the block is considered finalized.

6.  **Chain Update**: All online nodes add the finalized block to their local copy of the blockchain. The block proposer is rewarded with a small amount of new stake.

7.  **Failure Case**: If the consensus threshold is not met within a round (e.g., because the proposer was offline or not enough validators agreed), the block is discarded, and the network moves to the next round, where a new proposer will be selected.

## Usage Example

To run the simulation, follow these steps:

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/your-username/drob.git
    cd drob
    ```

2.  **Set up a virtual environment and install dependencies:**
    ```bash
    python -m venv venv
    source venv/bin/activate  # On Windows, use `venv\Scripts\activate`
    pip install -r requirements.txt
    ```

3.  **Run the script:**
    ```bash
    python script.py
    ```

**Example Output:**

```
===========================================
=== Starting PoS Blockchain Simulation ====
===========================================
--- Setting up network with 10 validators ---
--- Creating Genesis Block ---

--- Round 1: Proposer is Node 7 ---
Node 7 (Address: a1b2c3d4...) proposed Block 1 with hash f0e1d2c3...
Broadcasting block to network for validation...
  -> Node 0 validates and votes for Block 1
  -> Node 1 validates and votes for Block 1
  -> Node 2 validates and votes for Block 1
  -> Node 3 validates and votes for Block 1
  -> Node 4 validates and votes for Block 1
  -> Node 5 validates and votes for Block 1
  -> Node 6 validates and votes for Block 1
  -> Node 8 validates and votes for Block 1
  -> Node 9 validates and votes for Block 1
Consensus check: 1000.00/1000.00 (100.00%) of online stake voted. Required: 66.67%
CONSENSUS REACHED: Block 1 is finalized.
Proposer Node 7 rewarded with 10. New stake: 110.00

...

*** Network Event: Node 3 is going offline. ***

--- Round 6: Proposer is Node 5 ---
Node 5 (Address: 4d5e6f7a...) proposed Block 6 with hash 9a8b7c6d...
Broadcasting block to network for validation...
  -> Node 0 validates and votes for Block 6
  ...
  -> Node 2 validates and votes for Block 6
  # Node 3 does not vote as it is offline
  -> Node 4 validates and votes for Block 6
  ...
Consensus check: 930.00/930.00 (100.00%) of online stake voted. Required: 66.67%
CONSENSUS REACHED: Block 6 is finalized.
Proposer Node 5 rewarded with 10. New stake: 120.00

...

===========================================
====== Simulation Finished ===============
===========================================

--- Final Blockchain State ---
  Block 0 | Proposer: network_ge... | Hash: 1234abcd... | Txs: 0
  Block 1 | Proposer: a1b2c3d4... | Hash: f0e1d2c3... | Txs: 3
  ...
  Block 15 | Proposer: 5e6f7a8b... | Hash: 8b7c6d5e... | Txs: 4

--- Final Validator Stakes ---
  Node 5: Stake = 130.00 (Online)
  Node 7: Stake = 120.00 (Online)
  ...
  Node 3: Stake = 100.00 (Offline)
```
