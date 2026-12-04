
from __future__ import annotations

import networkx as nx

from sqlalchemy.orm import Session

from src.data.database_models import (
    BitcoinBlock,
    BitcoinTransaction,
    BitcoinTransactionInput,
    BitcoinTransactionOutput,
)


def transaction_node_id(txid: str) -> str:
    """Return a unique graph identifier for a Bitcoin transaction."""
    return f"tx:{txid}"


def outpoint_node_id(txid: str, output_index: int) -> str:
    """Return a unique identifier for a Bitcoin UTXO outpoint."""
    return f"outpoint:{txid}:{output_index}"


def address_node_id(address: str) -> str:
    """Return a unique identifier for an observed Bitcoin address."""
    return f"address:{address}"


def build_bitcoin_transaction_graph(
    session: Session,
    block_height: int | None = None,
) -> nx.MultiDiGraph:
    """
    Build an observed Bitcoin UTXO graph from PostgreSQL records.

    Parameters
    ----------
    session:
        Active SQLAlchemy database session.

    block_height:
        Optional Bitcoin block height. When supplied, only transactions
        confirmed in that block are included. When omitted, all stored
        transactions are included.

    Graph node types
    ----------------
    transaction:
        An observed Bitcoin transaction.

    outpoint:
        A specific transaction output identified by (txid, output_index).

    address:
        An address associated with an observed output script.

    Graph relationships
    -------------------
    transaction -> outpoint:
        A transaction creates an output.

    outpoint -> transaction:
        A transaction spends a previous output.

    outpoint -> address:
        An output script is associated with an address.

    address -> outpoint:
        A previous output script was associated with an address.

    Important limitations
    ---------------------
    - An address does not establish the identity or ownership of a person.
    - External outpoints may reference transactions not stored locally.
    - The graph represents observed records, not the complete Bitcoin network.
    - No direct address-to-address payment relationship is inferred.
    """

    # ---------------------------------------------------------
    # 1. Initialise graph
    # ---------------------------------------------------------

    graph = nx.MultiDiGraph(
        name="FraudShield Bitcoin UTXO Graph",
        network="bitcoin",
        graph_semantics="observed_utxo_relationships",
        block_height_filter=block_height,
    )

    # ---------------------------------------------------------
    # 2. Retrieve transactions
    # ---------------------------------------------------------

    transaction_query = session.query(BitcoinTransaction)

    if block_height is not None:

        matching_block_hashes = (
            session.query(BitcoinBlock.block_hash)
            .filter(BitcoinBlock.height == block_height)
        )

        transaction_query = transaction_query.filter(
            BitcoinTransaction.block_hash.in_(
                matching_block_hashes
            )
        )

    transactions = transaction_query.all()

    transaction_ids = [
        transaction.txid
        for transaction in transactions
    ]

    # ---------------------------------------------------------
    # 3. Retrieve associated inputs and outputs
    # ---------------------------------------------------------

    if transaction_ids:

        inputs = (
            session.query(BitcoinTransactionInput)
            .filter(
                BitcoinTransactionInput.txid.in_(transaction_ids)
            )
            .all()
        )

        outputs = (
            session.query(BitcoinTransactionOutput)
            .filter(
                BitcoinTransactionOutput.txid.in_(transaction_ids)
            )
            .all()
        )

    else:
        inputs = []
        outputs = []

    # ---------------------------------------------------------
    # 4. Add transaction nodes
    # ---------------------------------------------------------

    for transaction in transactions:

        tx_node = transaction_node_id(transaction.txid)

        graph.add_node(
            tx_node,
            node_type="transaction",
            txid=transaction.txid,
            status=transaction.status,
            block_hash=transaction.block_hash,
            fee_sats=transaction.fee_sats,
            size_bytes=transaction.size,
            weight=transaction.weight,
        )

    # ---------------------------------------------------------
    # 5. Add output and address nodes
    # ---------------------------------------------------------

    for output in outputs:

        tx_node = transaction_node_id(output.txid)

        outpoint_node = outpoint_node_id(
            output.txid,
            output.output_index,
        )

        # Add UTXO/outpoint node.
        graph.add_node(
            outpoint_node,
            node_type="outpoint",
            txid=output.txid,
            output_index=output.output_index,
            value_sats=output.value_sats,
            script_type=output.script_type,
            address_observed=output.address is not None,
            source_transaction_observed=True,
        )

        # Transaction creates this output.
        graph.add_edge(
            tx_node,
            outpoint_node,
            relationship="creates_output",
            value_sats=output.value_sats,
            output_index=output.output_index,
        )

        # Associate output script with observed address.
        if output.address:

            address_node = address_node_id(output.address)

            graph.add_node(
                address_node,
                node_type="address",
                address=output.address,
            )

            graph.add_edge(
                outpoint_node,
                address_node,
                relationship="output_script_associated_with_address",
                value_sats=output.value_sats,
            )

    # ---------------------------------------------------------
    # 6. Add input spending relationships
    # ---------------------------------------------------------

    for transaction_input in inputs:

        if transaction_input.is_coinbase:
            continue

        spending_tx_node = transaction_node_id(
            transaction_input.txid
        )

        previous_txid = transaction_input.previous_txid

        previous_index = (
            transaction_input.previous_output_index
        )

        if previous_txid is None or previous_index is None:
            continue

        previous_outpoint = outpoint_node_id(
            previous_txid,
            previous_index,
        )

        # Previous output might not exist in our local database.
        if previous_outpoint not in graph:

            graph.add_node(
                previous_outpoint,
                node_type="outpoint",
                txid=previous_txid,
                output_index=previous_index,
                value_sats=transaction_input.prevout_value_sats,
                script_type=None,
                address_observed=(
                    transaction_input.prevout_address is not None
                ),
                source_transaction_observed=False,
            )

        # Previous output is consumed by the spending transaction.
        graph.add_edge(
            previous_outpoint,
            spending_tx_node,
            relationship="spent_by",
            input_index=transaction_input.input_index,
            value_sats=transaction_input.prevout_value_sats,
        )

        # Associate previous output script with its observed address.
        if transaction_input.prevout_address:

            address_node = address_node_id(
                transaction_input.prevout_address
            )

            graph.add_node(
                address_node,
                node_type="address",
                address=transaction_input.prevout_address,
            )

            graph.add_edge(
                address_node,
                previous_outpoint,
                relationship=(
                    "previous_output_script_associated_with_address"
                ),
                value_sats=transaction_input.prevout_value_sats,
            )

    # ---------------------------------------------------------
    # 7. Calculate graph statistics
    # ---------------------------------------------------------

    node_types = {
        "transaction": 0,
        "outpoint": 0,
        "address": 0,
    }

    for _, data in graph.nodes(data=True):

        node_type = data.get("node_type")

        if node_type in node_types:
            node_types[node_type] += 1

    relationship_counts = {
        "creates_output": 0,
        "spent_by": 0,
        "output_script_associated_with_address": 0,
        "previous_output_script_associated_with_address": 0,
    }

    for _, _, data in graph.edges(data=True):

        relationship = data.get("relationship")

        if relationship in relationship_counts:
            relationship_counts[relationship] += 1

    external_outpoints = sum(
        1
        for _, data in graph.nodes(data=True)
        if (
            data.get("node_type") == "outpoint"
            and data.get("source_transaction_observed") is False
        )
    )

    # ---------------------------------------------------------
    # 8. Attach metadata
    # ---------------------------------------------------------

    graph.graph.update(
        {
            "transaction_count": node_types["transaction"],
            "outpoint_count": node_types["outpoint"],
            "address_count": node_types["address"],
            "external_outpoint_count": external_outpoints,
            "input_relationship_count": relationship_counts["spent_by"],
            "output_relationship_count": relationship_counts[
                "creates_output"
            ],
            "total_nodes": graph.number_of_nodes(),
            "total_edges": graph.number_of_edges(),
            "relationship_counts": relationship_counts,
            "dataset_scope": (
                "block"
                if block_height is not None
                else "all_stored_transactions"
            ),
        }
    )

    return graph


def build_bitcoin_transaction_neighborhood(
    session: Session,
    txid: str,
) -> nx.MultiDiGraph:
    """
    Build a targeted, one-hop UTXO graph for a single transaction.

    Loads only the target transaction, its direct input creators and
    direct output spenders. It does not load the complete database graph.
    """
    from sqlalchemy import tuple_

    if not isinstance(txid, str) or not txid.strip():
        raise ValueError("txid must be a non-empty string")

    txid = txid.lower()

    graph = nx.MultiDiGraph(
        name="FraudShield Bitcoin Transaction Neighborhood",
        network="bitcoin",
        graph_semantics="observed_utxo_relationships",
        block_height_filter=None,
        dataset_scope="transaction_neighborhood",
        target_transaction_id=txid,
    )

    target = session.get(BitcoinTransaction, txid)

    if target is None:
        graph.graph.update({
            "transaction_count": 0,
            "outpoint_count": 0,
            "address_count": 0,
            "external_outpoint_count": 0,
            "input_relationship_count": 0,
            "output_relationship_count": 0,
            "total_nodes": 0,
            "total_edges": 0,
            "relationship_counts": {
                "creates_output": 0,
                "spent_by": 0,
                "output_script_associated_with_address": 0,
                "previous_output_script_associated_with_address": 0,
            },
        })
        return graph

    target_inputs = (
        session.query(BitcoinTransactionInput)
        .filter(BitcoinTransactionInput.txid == txid)
        .all()
    )

    target_outputs = (
        session.query(BitcoinTransactionOutput)
        .filter(BitcoinTransactionOutput.txid == txid)
        .all()
    )

    transactions = {txid: target}

    def add_transaction_node(transaction):
        node = transaction_node_id(transaction.txid)
        graph.add_node(
            node,
            node_type="transaction",
            txid=transaction.txid,
            status=transaction.status,
            block_hash=transaction.block_hash,
            fee_sats=transaction.fee_sats,
            size_bytes=transaction.size,
            weight=transaction.weight,
        )
        transactions[transaction.txid] = transaction
        return node

    target_node = add_transaction_node(target)

    # Retrieve the exact previous outputs referenced by target inputs.
    previous_pairs = {
        (item.previous_txid, item.previous_output_index)
        for item in target_inputs
        if (
            not item.is_coinbase
            and item.previous_txid is not None
            and item.previous_output_index is not None
        )
    }

    previous_outputs = []

    if previous_pairs:
        previous_outputs = (
            session.query(BitcoinTransactionOutput)
            .filter(
                tuple_(
                    BitcoinTransactionOutput.txid,
                    BitcoinTransactionOutput.output_index,
                ).in_(list(previous_pairs))
            )
            .all()
        )

    previous_output_map = {
        (item.txid, item.output_index): item
        for item in previous_outputs
    }

    # Add target input outpoints, their creators and address associations.
    for item in target_inputs:
        if item.is_coinbase:
            continue

        previous_txid = item.previous_txid
        previous_index = item.previous_output_index

        if previous_txid is None or previous_index is None:
            continue

        outpoint = outpoint_node_id(previous_txid, previous_index)
        previous_output = previous_output_map.get(
            (previous_txid, previous_index)
        )

        if previous_output is not None:
            creator = session.get(BitcoinTransaction, previous_txid)

            if creator is not None:
                creator_node = add_transaction_node(creator)
                graph.add_node(
                    outpoint,
                    node_type="outpoint",
                    txid=previous_txid,
                    output_index=previous_index,
                    value_sats=previous_output.value_sats,
                    script_type=previous_output.script_type,
                    address_observed=previous_output.address is not None,
                    source_transaction_observed=True,
                )
                graph.add_edge(
                    creator_node,
                    outpoint,
                    relationship="creates_output",
                    value_sats=previous_output.value_sats,
                    output_index=previous_index,
                )
            else:
                previous_output = None

        if previous_output is None:
            graph.add_node(
                outpoint,
                node_type="outpoint",
                txid=previous_txid,
                output_index=previous_index,
                value_sats=item.prevout_value_sats,
                script_type=None,
                address_observed=item.prevout_address is not None,
                source_transaction_observed=False,
            )

        graph.add_edge(
            outpoint,
            target_node,
            relationship="spent_by",
            input_index=item.input_index,
            value_sats=item.prevout_value_sats,
        )

        address = item.prevout_address or (
            previous_output.address if previous_output is not None else None
        )

        if address:
            address_node = address_node_id(address)
            graph.add_node(
                address_node,
                node_type="address",
                address=address,
            )
            graph.add_edge(
                address_node,
                outpoint,
                relationship="previous_output_script_associated_with_address",
                value_sats=item.prevout_value_sats,
            )

    # Add target outputs and their address associations.
    target_output_pairs = {
        (item.txid, item.output_index)
        for item in target_outputs
    }

    target_outpoint_ids = set()

    for item in target_outputs:
        outpoint = outpoint_node_id(item.txid, item.output_index)
        target_outpoint_ids.add(outpoint)

        graph.add_node(
            outpoint,
            node_type="outpoint",
            txid=item.txid,
            output_index=item.output_index,
            value_sats=item.value_sats,
            script_type=item.script_type,
            address_observed=item.address is not None,
            source_transaction_observed=True,
        )

        graph.add_edge(
            target_node,
            outpoint,
            relationship="creates_output",
            value_sats=item.value_sats,
            output_index=item.output_index,
        )

        if item.address:
            address_node = address_node_id(item.address)
            graph.add_node(
                address_node,
                node_type="address",
                address=item.address,
            )
            graph.add_edge(
                outpoint,
                address_node,
                relationship="output_script_associated_with_address",
                value_sats=item.value_sats,
            )

    # Find transactions that directly spend target outputs.
    spending_inputs = []

    if target_output_pairs:
        spending_inputs = (
            session.query(BitcoinTransactionInput)
            .filter(
                tuple_(
                    BitcoinTransactionInput.previous_txid,
                    BitcoinTransactionInput.previous_output_index,
                ).in_(list(target_output_pairs))
            )
            .all()
        )

    spending_txids = {
        item.txid
        for item in spending_inputs
        if item.txid != txid
    }

    if spending_txids:
        spending_transactions = (
            session.query(BitcoinTransaction)
            .filter(BitcoinTransaction.txid.in_(spending_txids))
            .all()
        )

        for transaction in spending_transactions:
            add_transaction_node(transaction)

    for item in spending_inputs:
        if item.txid == txid:
            continue

        outpoint = outpoint_node_id(
            item.previous_txid,
            item.previous_output_index,
        )

        if outpoint not in target_outpoint_ids:
            continue

        spender_node = transaction_node_id(item.txid)

        if spender_node not in graph:
            continue

        graph.add_edge(
            outpoint,
            spender_node,
            relationship="spent_by",
            input_index=item.input_index,
            value_sats=item.prevout_value_sats,
        )

    # Preserve the graph metadata contract of the full graph builder.
    node_types = {
        "transaction": 0,
        "outpoint": 0,
        "address": 0,
    }

    for _, data in graph.nodes(data=True):
        node_type = data.get("node_type")
        if node_type in node_types:
            node_types[node_type] += 1

    relationship_counts = {
        "creates_output": 0,
        "spent_by": 0,
        "output_script_associated_with_address": 0,
        "previous_output_script_associated_with_address": 0,
    }

    for _, _, data in graph.edges(data=True):
        relationship = data.get("relationship")
        if relationship in relationship_counts:
            relationship_counts[relationship] += 1

    external_outpoints = sum(
        1
        for _, data in graph.nodes(data=True)
        if (
            data.get("node_type") == "outpoint"
            and data.get("source_transaction_observed") is False
        )
    )

    graph.graph.update({
        "transaction_count": node_types["transaction"],
        "outpoint_count": node_types["outpoint"],
        "address_count": node_types["address"],
        "external_outpoint_count": external_outpoints,
        "input_relationship_count": relationship_counts["spent_by"],
        "output_relationship_count": relationship_counts["creates_output"],
        "total_nodes": graph.number_of_nodes(),
        "total_edges": graph.number_of_edges(),
        "relationship_counts": relationship_counts,
    })

    return graph


def build_bitcoin_address_neighborhood(
    session: Session,
    address: str,
) -> nx.MultiDiGraph:
    """
    Build a targeted UTXO graph for one Bitcoin address.

    Includes:
    - Transactions creating outputs associated with the address.
    - Transactions spending outputs associated with the address.
    - Previous output creators when their records are available.
    - External outpoints when previous output records are unavailable.

    Does not load unrelated transactions or construct the full dataset graph.
    """
    from sqlalchemy import tuple_

    if not isinstance(address, str) or not address.strip():
        raise ValueError("address must be a non-empty string")

    graph = nx.MultiDiGraph(
        name="FraudShield Bitcoin Address Neighborhood",
        network="bitcoin",
        graph_semantics="observed_utxo_relationships",
        block_height_filter=None,
        dataset_scope="address_neighborhood",
        target_address=address,
    )

    # ---------------------------------------------------------
    # 1. Retrieve records directly associated with the address
    # ---------------------------------------------------------

    address_outputs = (
        session.query(BitcoinTransactionOutput)
        .filter(BitcoinTransactionOutput.address == address)
        .all()
    )

    address_inputs = (
        session.query(BitcoinTransactionInput)
        .filter(
            BitcoinTransactionInput.prevout_address == address
        )
        .all()
    )

    output_pairs = {
        (item.txid, item.output_index)
        for item in address_outputs
    }

    input_previous_pairs = {
        (item.previous_txid, item.previous_output_index)
        for item in address_inputs
        if (
            not item.is_coinbase
            and item.previous_txid is not None
            and item.previous_output_index is not None
        )
    }

    # ---------------------------------------------------------
    # 2. Find transactions that spend address-associated outputs
    # ---------------------------------------------------------

    spending_inputs = []

    if output_pairs:
        spending_inputs = (
            session.query(BitcoinTransactionInput)
            .filter(
                tuple_(
                    BitcoinTransactionInput.previous_txid,
                    BitcoinTransactionInput.previous_output_index,
                ).in_(list(output_pairs))
            )
            .all()
        )

    # ---------------------------------------------------------
    # 3. Retrieve previous output records for matching inputs
    # ---------------------------------------------------------

    previous_pairs = input_previous_pairs | {
        (
            item.previous_txid,
            item.previous_output_index,
        )
        for item in spending_inputs
        if (
            not item.is_coinbase
            and item.previous_txid is not None
            and item.previous_output_index is not None
        )
    }

    previous_outputs = []

    if previous_pairs:
        previous_outputs = (
            session.query(BitcoinTransactionOutput)
            .filter(
                tuple_(
                    BitcoinTransactionOutput.txid,
                    BitcoinTransactionOutput.output_index,
                ).in_(list(previous_pairs))
            )
            .all()
        )

    previous_output_map = {
        (item.txid, item.output_index): item
        for item in previous_outputs
    }

    # ---------------------------------------------------------
    # 4. Collect only relevant transactions
    # ---------------------------------------------------------

    relevant_txids = {
        item.txid
        for item in address_outputs
    }

    relevant_txids.update(
        item.txid
        for item in address_inputs
    )

    relevant_txids.update(
        item.txid
        for item in spending_inputs
        if not item.is_coinbase
    )

    relevant_txids.update(
        previous_txid
        for previous_txid, _ in previous_pairs
    )

    transactions = {}

    if relevant_txids:
        transaction_records = (
            session.query(BitcoinTransaction)
            .filter(
                BitcoinTransaction.txid.in_(list(relevant_txids))
            )
            .all()
        )

        transactions = {
            item.txid: item
            for item in transaction_records
        }

    # ---------------------------------------------------------
    # 5. Graph node helpers
    # ---------------------------------------------------------

    def add_transaction_node(txid: str) -> str:
        node = transaction_node_id(txid)

        transaction = transactions.get(txid)

        if transaction is not None:
            graph.add_node(
                node,
                node_type="transaction",
                txid=transaction.txid,
                status=transaction.status,
                block_hash=transaction.block_hash,
                fee_sats=transaction.fee_sats,
                size_bytes=transaction.size,
                weight=transaction.weight,
            )

        return node

    def add_address_node(address_value: str) -> str:
        node = address_node_id(address_value)

        graph.add_node(
            node,
            node_type="address",
            address=address_value,
        )

        return node

    def add_outpoint_node(
        txid: str,
        output_index: int,
        value_sats,
        script_type,
        address_observed: bool,
        source_transaction_observed: bool,
    ) -> str:
        node = outpoint_node_id(txid, output_index)

        graph.add_node(
            node,
            node_type="outpoint",
            txid=txid,
            output_index=output_index,
            value_sats=value_sats,
            script_type=script_type,
            address_observed=address_observed,
            source_transaction_observed=source_transaction_observed,
        )

        return node

    # ---------------------------------------------------------
    # 6. Add outputs associated with the requested address
    # ---------------------------------------------------------

    for output in address_outputs:
        creator_node = add_transaction_node(output.txid)

        if creator_node not in graph:
            continue

        outpoint = add_outpoint_node(
            output.txid,
            output.output_index,
            output.value_sats,
            output.script_type,
            True,
            True,
        )

        graph.add_edge(
            creator_node,
            outpoint,
            relationship="creates_output",
            value_sats=output.value_sats,
            output_index=output.output_index,
        )

        address_node = add_address_node(address)

        graph.add_edge(
            outpoint,
            address_node,
            relationship="output_script_associated_with_address",
            value_sats=output.value_sats,
        )

    # ---------------------------------------------------------
    # 7. Add inputs that reference the requested address
    # ---------------------------------------------------------

    for transaction_input in address_inputs:
        if transaction_input.is_coinbase:
            continue

        previous_txid = transaction_input.previous_txid
        previous_index = transaction_input.previous_output_index

        if previous_txid is None or previous_index is None:
            continue

        spender_node = add_transaction_node(transaction_input.txid)

        if spender_node not in graph:
            continue

        previous_output = previous_output_map.get(
            (previous_txid, previous_index)
        )

        if previous_output is not None:
            creator_node = add_transaction_node(previous_txid)

            if creator_node in graph:
                outpoint = add_outpoint_node(
                    previous_txid,
                    previous_index,
                    previous_output.value_sats,
                    previous_output.script_type,
                    previous_output.address is not None,
                    True,
                )

                graph.add_edge(
                    creator_node,
                    outpoint,
                    relationship="creates_output",
                    value_sats=previous_output.value_sats,
                    output_index=previous_index,
                )
            else:
                previous_output = None

        if previous_output is None:
            outpoint = add_outpoint_node(
                previous_txid,
                previous_index,
                transaction_input.prevout_value_sats,
                None,
                True,
                False,
            )

        graph.add_edge(
            outpoint,
            spender_node,
            relationship="spent_by",
            input_index=transaction_input.input_index,
            value_sats=transaction_input.prevout_value_sats,
        )

        address_node = add_address_node(address)

        graph.add_edge(
            address_node,
            outpoint,
            relationship="previous_output_script_associated_with_address",
            value_sats=transaction_input.prevout_value_sats,
        )

    # ---------------------------------------------------------
    # 8. Add transactions spending address-associated outputs
    # ---------------------------------------------------------

    for transaction_input in spending_inputs:
        if transaction_input.is_coinbase:
            continue

        previous_txid = transaction_input.previous_txid
        previous_index = transaction_input.previous_output_index

        if previous_txid is None or previous_index is None:
            continue

        pair = (previous_txid, previous_index)

        if pair not in output_pairs:
            continue

        spender_node = add_transaction_node(transaction_input.txid)

        if spender_node not in graph:
            continue

        outpoint = outpoint_node_id(
            previous_txid,
            previous_index,
        )

        if outpoint not in graph:
            continue

        graph.add_edge(
            outpoint,
            spender_node,
            relationship="spent_by",
            input_index=transaction_input.input_index,
            value_sats=transaction_input.prevout_value_sats,
        )

    # ---------------------------------------------------------
    # 9. Calculate graph statistics
    # ---------------------------------------------------------

    node_types = {
        "transaction": 0,
        "outpoint": 0,
        "address": 0,
    }

    for _, data in graph.nodes(data=True):
        node_type = data.get("node_type")

        if node_type in node_types:
            node_types[node_type] += 1

    relationship_counts = {
        "creates_output": 0,
        "spent_by": 0,
        "output_script_associated_with_address": 0,
        "previous_output_script_associated_with_address": 0,
    }

    for _, _, data in graph.edges(data=True):
        relationship = data.get("relationship")

        if relationship in relationship_counts:
            relationship_counts[relationship] += 1

    external_outpoints = sum(
        1
        for _, data in graph.nodes(data=True)
        if (
            data.get("node_type") == "outpoint"
            and data.get("source_transaction_observed") is False
        )
    )

    stored_transaction_count = (
        session.query(BitcoinTransaction.txid).count()
    )

    graph.graph.update({
        "transaction_count": node_types["transaction"],
        "stored_transaction_count": stored_transaction_count,
        "outpoint_count": node_types["outpoint"],
        "address_count": node_types["address"],
        "external_outpoint_count": external_outpoints,
        "input_relationship_count": relationship_counts["spent_by"],
        "output_relationship_count": relationship_counts["creates_output"],
        "total_nodes": graph.number_of_nodes(),
        "total_edges": graph.number_of_edges(),
        "relationship_counts": relationship_counts,
    })

    return graph
