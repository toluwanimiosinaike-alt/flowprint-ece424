from cc_graph import CrossCorrelationGraph
from cc_graph_3 import CrossCorrelationGraph3
#That line imports the class CrossCorrelationGraph3 from the file cc_graph_3.py
from cluster import Cluster
from fingerprint import Fingerprint
from itertools import combinations
#It brings the combinations function from itertools.itertools

#the combination function takes a group of things and lists every possible pair of them

import networkx as nx
import numpy as np

class Fingerprints(object):

    def __init__(self, cluster, batch=3600, window=5, correlation=0.2, similarity=0.5):
        # Initialise cluster
        self.cluster = cluster
        # Initialise fingerprints
        self.fingerprints = list()

        # Set threshold fingerprint match
        self.batch  = batch
        #how big a chunk of traffic to look at at once (in seconds)
        #The whole capture is cut into time chunks, and each chunk gets its own set of fingerprints.
        # With batch=3600, every hour of traffic is processed on its own.
        self.window = window
        # Each batch is cut further into small time slots of window seconds
        # Two destinations count as active together if both had traffic in the same slot.

        #With window=5, a batch is divided into 5-second slots.
        self.correlation = correlation
        #A destination, gets a list of every slot it was active in,
        # e.g. A: app's API server	{0, 1, 4, 7}

        #After two slot lists are compared, the score decides whether those two detsinations get
        #get linked

        #example
        #        A = {0, 1, 4, 7}
        #        B = {0, 1, 4, 8}

        #   Intersection (slots in both): {0, 1, 4}, so 3
        #   Union (slots in either): {0, 1, 4, 7, 8}, so 5
        #   Score = 3 / 5 = 0.6

        #The score is the Jaccard similarity of the two slot sets:
        # the number of slots they share, divided by the number of slots either one was active in.

        #how often two destinations must show up together to get linked (0 to 1)
        #So this correlation is the threshold
        
        self.similarity  = similarity

        #similarity: how alike two fingerprints must be to merge (0 to 1)

        #A fingerprint is a set of destinations, meaning (IP, port) pairs, plus TLS certificates.
        # Two fingerprints are scored as:

        #They're compared with the same Jaccard formula as before.
        # The difference is what gets compared: the sets of destinations and
        # certificates inside each fingerprint, instead of time slots.



        #This is the main idea of FlowPrint.
        # When you open an app,
        # it contacts several servers at about the same time
        #Those destinations keep showing up in the same time windows whenever that app is in use.

    ########################################################################
    #                          Fit-Predict method                          #
    ########################################################################

    def fit_predict(self, X, y=None):
        """Create fingerprints from given samples in X.
            Parameters
            ----------
            X : array-like of shape=(n_samples,)
                Samples (Flow objects) from which to generate fingerprints.

            y : array-like of shape=(n_samples,), optional
                Labels corresponding to X.
                If given, these are used to give a prediction based on
                represented fingerprints. I.e. each fingerprint is labeled based
                on its corresponding samples. Each flow will get the label of
                the fingerprint it belongs to.

            Returns
            -------
            result : np.array of shape=(n_samples,)
                Resulting labels (if y is given) or fingerprints (otherwise).
            """
        if y is None:
            return self.fit_predict_fingerprints(X)
        else:
            return self.fit_predict_labels(X, y)

    def fit_predict_fingerprints(self, X, y=None):
        #It is the main driver of fingerprints.py It takes all the flows,
        #splits them into time batches, runs the fingerprinting steps on each batch
        # and returns one fingerprint per flow.
        # So a batch contains multiple flows separated by time
        # Which is how each batch gets its own set of fingerprints
        """Create fingerprints from given samples in X.

            Parameters
            ----------
            X : array-like of shape=(n_samples,)
                Samples (Flow objects) from which to generate fingerprints.

            y : array-like of shape=(n_samples,), optional
                Labels corresponding to X. If given, they will be encorporated
                into each fingerprint.

            Returns
            -------
            result : np.array of shape=(n_samples,)
                Resulting fingerprints.
            """
        # Empty fingerprints
        self.fingerprints = list()

        # Transform to arrays
        X = np.asarray(X)
        y = np.asarray(y) if y is not None else np.zeros(X.shape[0], dtype=int)

        # Initialise result
        result = (np.zeros(X.shape[0]) - 1).astype(object)
        # X.shape[0] is the number flows
        # np.zeros() makes an array of X.shape[0] zeros
        # - 1 subtracts 1 from every element,

        # -1 means "no fingerprint yet."
        # It's a placeholder,
        # the same way the code uses -1 elsewhere for unassigned.

        # Changes the array's type from numbers to object, meaning each slot can hold any Python object.

        ####################################################################
        #                  Divide into buckets of 1 hour                   #
        ####################################################################

        # Sort X and y by time
        sort_time = np.argsort(X)
        #X holds Flow objects, not numbers,
        # so numpy has no built-in way to rank them.
        # It falls back on Python's < operator.

        #For a class, a < b runs a.__lt__(b).
        # Flow defines __lt__ as "whichever flow's first packet came earlier,"
        # so np.argsort(X) sorts the flows by start time.

        # argsort doesn't sort the array itself.
        # It returns the positions you'd read from,
        # in order, to get a sorted array:

        # sort_time = [1, 3, 0, 2]

        # That reads as: the earliest flow is at index 1 (t=10),
        # then index 3 (t=20), then index 0 (t=30),
        # then index 2 (t=40).
        sort_orig = np.argsort(sort_time)

        # sort_orig = np.argsort(sort_time)
        # Running argsort on the result of an argsort gives you the undo order:

        #sort_orig = [2, 0, 3, 1]

        X_orig = X[sort_time]
        y_orig = y[sort_time]

        # Indexing an array with a list of positions picks out the elements in that order:

        # Divide X and y in bins of size batch
        sort_hour = np.array([x.time_start() for x in X_orig])
        # time_start is a flow method that provides the timestamp of the first packet in the flow

        # sort_hour is an ordered list of start times, one per flow. It's in order
        # because X_orig was already sorted.


        # Compute number of required bins
        if sort_hour.shape[0]:
            bins = int(np.ceil((max(sort_hour) - min(sort_hour)) / self.batch))
        else:
            bins = 0
        # Get edges of 1 hour bins
        _, edges = np.histogram(sort_hour, bins=max(1, bins))
        # It finds the time boundaries between batches.
        # np.histogram cuts the range of start times into equal-width pieces
        # and returns where each piece begins and ends.

        # What np.histogram returns.
        # It gives back two things:
        #
        # counts: how many values fall in each piece
        # edges: the boundary values between the pieces

        # _ is a Python convention meaning "I'm throwing this value away,"
        # so _, edges = ... discards the counts and keeps the edges.

        #Example: flows start between t=0 and t=9000 seconds, and batch=3600
        # The line before computed bins = ceil(9000 / 3600) = ceil(2.5) = 3
        # np.histogram(sort_hour, bins=3) splits 0 → 9000 into 3 equal pieces:

        #edges = [0, 3000, 6000, 9000]
        # 3 pieces always have 4 edges. Batch 1 is 0–3000,
        # batch 2 is 3000–6000,
        # and batch 3 is 6000–9000.

        # Sort indices into 1 hour bins
        bins = np.digitize(sort_hour, edges[:-1])

        # It labels each flow with the bin it falls into, using the boundaries from histogram.

        # What np.digitize does: for each value,
        # it finds which interval between the boundaries the value falls in,
        # and returns that interval's number.
        # Each interval includes its left boundary and excludes its right one.

        # bins = [1, 1, 2, 3, 3]

        # Loop over each 1 hour bin
        for bin in np.unique(bins):

            ################################################################
            #                Create fingerprints per batch                 #
            ################################################################
            # Get data for given hour
            X = X_orig[bins == bin]
            #picks out the flows in the current bin, and stores them in X
            y = y_orig[bins == bin]

            prediction = self._fit_single_batch_(X, y)
            # An array of fingerprints.(one fingerprint per flow)
            result[bins == bin] = prediction
            #It picks out the slots in result that belong to the current bin
            # the fingerprints align with the slots. Because of how the code is setup

            # # Create clustering instance
            # cluster = self.cluster.copy()
            #
            # # Fit cluster
            # cluster.fit(X, y)
            # # Fit a cross-correlation graph
            # graph = CrossCorrelationGraph(cluster, window=self.window,
            #             cc_threshold=self.correlation).fit_graph(X)
            #
            # # Get cliques from graph as fingerprints
            # fingerprints = list(Fingerprint(c) for c in nx.find_cliques(graph)
            #                     if len(c) > 1)
            #
            # # Predict cluster
            # pred = cluster.predict(X)
            # translation = cluster.get_cluster_dict()
            # pred = [translation.get(p) for p in pred]
            #
            # # Assign each prediction to a fingerprint
            # table = dict()
            # for p in np.unique(pred):
            #     entry = [fp for fp in fingerprints if p in fp]
            #     if not entry:
            #         table[p] = Fingerprint()
            #     else:
            #         table[p] = max(entry, key=lambda x: len(x))
            #
            # # Get results
            # prediction = np.array([table.get(p) for p in pred])
            # # For unknown results assign nearest neighbour
            # prediction = self.assign_nearest(X, prediction)
            # # Merge similar fingerprints
            # prediction = self.merge_fingerprints(prediction, self.similarity)
            # # Set partial result of this hour
            # result[bins == bin] = prediction
            #
            # # Append fingerprints to histsory of fingerprints
            # self.fingerprints.append(fingerprints)

        # Merge similar fingerprints on all timeslots
        result = self.merge_fingerprints(result, self.similarity)
        # For unknown results assign nearest neighbour
        result = self.assign_nearest(X_orig, result)

        # They run the same two cleanup steps from _fit_single_batch_ again,
        # but this time on all flows from every batch at once.

        # Return result
        return result[sort_orig]

    def fit_predict_labels(self, X, y):
        """Create fingerprints from given samples in X.

            Parameters
            ----------
            X : array-like of shape=(n_samples,)
                Samples (Flow objects) from which to generate fingerprints.

            y : array-like of shape=(n_samples,)
                Labels corresponding to X. These are used to give a prediction
                based on represented fingerprints. I.e. each fingerprint is
                labeled based on its corresponding samples. Each flow will get
                the label of the fingerprint it belongs to.

            Returns
            -------
            result : np.array of shape=(n_samples,)
                Resulting labels (if y is given) or fingerprints (otherwise).
            """
        # Empty fingerprints
        self.fingerprints = list()

        # Retrieve fingerprints for each item
        fingerprints = self.fit_predict_fingerprints(X, y)
        # Get labels
        labels = np.array([fp.label for fp in fingerprints])
        # Return result
        return labels


    # _fit_single_batch_ takes the flows from one batch
    # and returns one fingerprint per flow
    def _fit_single_batch_(self, X, y=None):
        """Fit method for a single bin of data"""
        # Create clustering instance
        #creates a copy of the clusterer object that was instantiated in the
        #constructor
        cluster = self.cluster.copy()

        # Fit cluster
        cluster.fit(X, y)
        #cluster.fit(X, y) groups each flow into a cluster and fills two dictionaries:
        # one maps (IP, port) to a cluster and
        # other maps a TLS certificate to a cluster.


        # # Fit a cross-correlation graph
        # graph = CrossCorrelationGraph(cluster, window=self.window,
        #             cc_threshold=self.correlation).fit_graph(X)
        #
        # # Get cliques from graph as fingerprints
        # fingerprints = list(Fingerprint(c) for c in nx.find_cliques(graph)
        #                     if len(c) > 1)

        # TODO added for testing
        cliques = CrossCorrelationGraph3(cluster, window=self.window,
                    cc_threshold=self.correlation).fit_cliques(X)

        # CrossCorrelationGraph3 is a class in cc_graph_3.py
        # This line creates an object from that class.

        #fit_cliques(X):
        # Cut time into window-second slots and record which slots each destination is active in.
        # Merge destinations with identical slot sets into one node.
        # Score every pair of nodes with Jaccard.
        # Link the pairs whose score is ≥ cc_threshold.
        # Find the cliques, expanding each node back into its destinations.

        # A clique is a group of nodes in a graph where every node is connected to every other node in the group.
        # Nobody in the group is missing a link to anybody else.

        #Nodes aren't useful yet .
        # because a fingerprint needs real destinations, not slot sets.
        # "Expanding" means replacing each node with the destinations it stands for,
        # then combining them:


        fingerprints = list(Fingerprint(c) for c in cliques if len(c) > 1)

        # It turns each clique that has more than one destination into a Fingerprint object, and collects them all into a list.

        # Predict cluster
        pred = cluster.predict(X)
        # Returns the ID number of each flow's cluster, not the cluster
        # object itself.
        translation = cluster.get_cluster_dict()
        pred = [translation.get(p) for p in pred]
        # Since translation is a dictionary with key-value pairs of
        # ID-numbers to clusters
        # pred is now a list of clusters in this batch

        # Assign each prediction to a fingerprint
        table = dict()
        for p in np.unique(pred):
        # np.unique takes an array and returns each distinct value once, sorted.
        # Now we're looping through a list that hold one cluster per flow
            entry = [fp for fp in fingerprints if p in fp]
            # List comprehension with a filter.
            # go through every fingerprint and keep the ones where p in fp is True.
            # A Fingerprint is a frozenset of clusters,
            # so p in fp just asks whether this cluster is in that set.

            # entry is a list of fingerprints, specifically the ones that contain this one p
            if not entry:
                table[p] = Fingerprint()
                # An empty list counts as False in Python,
                # so not entry is True when nothing matched.
                # Fingerprint() with no arguments creates an empty fingerprint,
                # which means "no fingerprint yet."
                #
            else:
                table[p] = max(entry, key=lambda x: len(x))
                # max(entry) picks the biggest item from entry.
                # key=lambda x: len(x) tells max what "biggest" means: compare by len(x),
                # the number of clusters in each fingerprint.
                # lambda x: len(x) is a lambda, a tiny unnamed function written in one line.

                #

        # Get results
        #prediction hold one fingerprint per flow.
        prediction = np.array([table.get(p) for p in pred])

        # For unknown results assign nearest neighbour
        prediction = self.assign_nearest(X, prediction)
        #assign_nearest gives a fingerprint to every flow that ended up with an empty one.

        # Merge similar fingerprints
        prediction = self.merge_fingerprints(prediction, self.similarity)
        # combines fingerprints that are similar enough into one bigger fingerprint,
        # then updates every flow to use the merged version.

        # Append fingerprints to histsory of fingerprints
        self.fingerprints.append(fingerprints)

        # Return prediction
        return prediction

    ########################################################################
    #                          Auxiliary methods                           #
    ########################################################################

    def activity(self, X, cluster, interval=5):
        """Extracts intervals of active clusters.

            Parameters
            ----------
            X : iterable of Flow
                Flows from which to compute activity.

            cluster : Cluster
                Cluster to use for computing activity.

            interval : float, default=5
                Number of seconds for each interval

            Returns
            -------
            activity : list of set
                Sets of simultaniously active clusters per interval.

            flows : list of set
                Sets of simultaniously active flows per interval.
            """
        # Get clusters
        clusters     = cluster.predict(X)
        cluster_dict = cluster.get_cluster_dict()
        clusters     = [cluster_dict.get(c) for c in clusters]

        # Get all flows with timestamp in each interval
        samples = list()

        # Loop over all clusters
        for (index, flow), cluster in zip(enumerate(X), clusters):
            # Get timestamps from flow
            timestamps = list(sorted(flow.timestamps))
            # Get first timestamp
            start = timestamps[0]

            # Initialise new entry to samples
            entries = [(start, index, cluster)]

            # Add one timestamp for every interval
            for timestamp in sorted(flow.timestamps):
                # Check new interval
                if timestamp > start + interval:
                    # Add new entry
                    entries.append((timestamp, index, cluster))
                    # Reset start
                    start = timestamp

            # Add entries to samples
            samples.extend(entries)

        # Sort by timestamp
        samples = list(sorted(samples))

        # Create activity sets of clusters
        activity = list()
        flows    = list()

        # Set start time
        start  = samples[0][0]
        active_clusters = set()
        active_flows    = set()

        # Loop over all entries
        for ts, flow_index, cluster in samples:
            # Skip anomalies
            if cluster.get_id() != -1:
                # In case of next timeframe dump active set
                if ts > start + interval:
                    # Reset last timestamp
                    start = ts

                    # Add activity
                    activity.append(active_clusters)
                    flows   .append(active_flows)

                    # Reset active clusters and flows
                    active_clusters = set()
                    active_flows    = set()

                # Add current cluster and flow
                active_clusters.add(cluster)
                active_flows   .add(flow_index)

        # Add final set if any
        if active_clusters:
            activity.append(active_clusters)
            flows   .append(active_flows)

        # Return full activity
        return activity, flows

    def assign_nearest(self, X, y):
        """Set unassigned labels to that of nearest neighbours.

            Parameters
            ----------
            X : np.array of shape=(n_flows,)
                Array of original flows.

            y : np.array of shape=(n_flows,) and dtype=int
                Array of original labels. Unlabeled items should have label -1.

            Returns
            -------
            result : np.array of shape=(n_flows,) and dtype=int
                Array of new labels. Without any -1 labels.
            """
        # Get sortings
        sort_time = np.argsort(X)
        sort_orig = np.argsort(sort_time)

        # Sort by time
        X = X[sort_time]
        y = y[sort_time]

        # Get blocks of unassigned labels
        blocks = list()
        block  = list()
        for i, fingerprint in enumerate(y):
        # enumerate lets you loop over a list and
        # get both the position and the item at the same time.
            if fingerprint and block:
                blocks.append(block)
                block = list()
            elif not fingerprint:
                block.append(i)
        if block:
            blocks.append(block)

        # For each block compute new labels
        for block in blocks:
            # Get left and right index of block
            left  = min(block) - 1
            right = max(block) + 1

            # Get left and right times + labels
            left_t  = X[left ].time_start() if left >= 0 else float('inf')
            left_y  = y[left ]              if left >= 0 else Fingerprint()
            right_t = X[right].time_start() if right < X.shape[0] else float('inf')
            right_y = y[right]              if right < X.shape[0] else Fingerprint()

            # Assign new labels per block
            for i in block:
                if abs(X[i].time_start()-left_t) < abs(X[i].time_start()-right_t):
                    y[i] = left_y
                else:
                    y[i] = right_y

        # Sort back to original
        y = y[sort_orig]

        # Return result
        return y

    def merge_fingerprints(self, fingerprints, threshold=1):
        """Merge fingerprints based on similarity.

            Parameters
            ----------
            fingerprints : list
                List of fingerprints to merge.

            Returns
            -------
            result : list
                Merged fingerprints
            """
        # Initialise result
        result = np.zeros(fingerprints.shape[0], dtype=fingerprints.dtype)

        # Retrieve unique fingerprints
        unique = set(fingerprints)

        # If threshold is 0 everything is equal
        if threshold == 0:
            # Create empty fingerprint
            fingerprint = Fingerprint()
            # Merge all fingerprints
            for fp in unique:
                fingerprint = fingerprint.merge(fp)
            # Set result to big fingerprint
            result = np.array([fingerprint for fp in fingerprints])

        # Check if partial matches should be merged, i.e. 0 < threshold < 1
        elif threshold < 1:
            # Initialise fingerprinting pairs to merge
            pairs = set()
            # Loop over fingerprinting pairs
            for fp1, fp2 in self.score_combinations(unique, threshold):
                # Check if comparison score is above threshold
                if fp1.compare(fp2) >= threshold:
                    # Add pairs
                    pairs.add((fp1, fp2))

            # Create mapping
            mapping = dict()
            # Loop over all fingerprints to be merged
            for fp1, fp2 in pairs:
                # Create merged fingerprint
                fp_merged = fp1.merge(fp2)
                # Check for double mapping fp1
                if fp1 in mapping:
                    fp_merged = fp_merged.merge(mapping.get(fp1))
                # Check for double mapping fp2
                if fp2 in mapping:
                    fp_merged = fp_merged.merge(mapping.get(fp2))

                mapping[fp1] = fp_merged
                mapping[fp2] = fp_merged

            # Apply mapping
            result = np.array([mapping.get(fp, fp) for fp in fingerprints])

        # Return new fingerprints
        return result

    def merge_fingerprints_old(self, fingerprints, threshold=1):
        """Merge fingerprints based on similarity.
            TODO remove: this is a slow implementation

            Parameters
            ----------
            fingerprints : list
                List of fingerprints to merge.

            Returns
            -------
            result : list
                Merged fingerprints
            """
        # Initialise result
        result = np.zeros(fingerprints.shape[0], dtype=fingerprints.dtype)

        # Retrieve unique fingerprints
        unique = dict()
        # Loop over all fingerprints
        for fingerprint in fingerprints:
            # Get fingerprint hash
            fp_hash = fingerprint.as_set()
            # Add fingerprint to hashed version
            unique[fp_hash] = unique.get(fp_hash, Fingerprint()).merge(fingerprint)

        # Set results to merged version
        result = np.array([unique[fp.as_set()] for fp in fingerprints])

        # If threshold is 0 everything is equal
        if threshold == 0:
            # Create empty fingerprint
            fingerprint = Fingerprint()
            # Merge all fingerprints
            for fp in unique.values():
                fingerprint = fingerprint.merge(fp)
            # Set result to big fingerprint
            result = np.array([fingerprint for fp in fingerprints])

        # Check if partial matches should be merged, i.e. 0 < threshold < 1
        elif threshold < 1:
            # Initialise fingerprinting pairs to merge
            pairs = set()
            # Loop over fingerprinting pairs
            for fp1, fp2 in self.score_combinations(result, threshold):
                # Check if comparison score is above threshold
                if fp1.compare(fp2) >= threshold:
                    # Add pairs
                    pairs.add((fp1, fp2))

            # Create mapping
            mapping = dict()
            # Loop over all fingerprints to be merged
            for fp1, fp2 in pairs:
                # Create merged fingerprint
                fp_merged = fp1.merge(fp2)
                # Check for double mapping fp1
                if fp1 in mapping:
                    fp_merged = fp_merged.merge(mapping.get(fp1))
                # Check for double mapping fp2
                if fp2 in mapping:
                    fp_merged = fp_merged.merge(mapping.get(fp2))

                mapping[fp1] = fp_merged
                mapping[fp2] = fp_merged

            # Apply mapping
            result = np.array([mapping.get(fp, fp) for fp in result])

        # Return new fingerprints
        return result

    def score_combinations(self, fingerprints, threshold):
        """Generator for combinations of fingerprints where can be > threshold.

            Parameters
            ----------
            fingerprints : iterable
                Iterable of fingerprints

            threshold : float
                Threshold that specifies whether fingerprints should match.

            Yields
            ------
            fingerprint1, fingerprint2 : Fingerprint
                Fingerprints which may have a similarity score >= threshold
            """
        # Get unique fingerprints
        fingerprints = set(fingerprints)

        # Only compare fingerprints of similar lengths
        lengths = dict()
        # Loop over all fingerprints
        for fp in fingerprints:
            # Get fingerprint length
            length = len(fp.destinations) + len(fp.certificates)
            # Set fingerprint lengths
            lengths[length] = lengths.get(length, set()) | set([fp])

        # Get possible combinations of lengths
        for length, fingerprints in sorted(lengths.items()):
            # Skip length 0, they cannot be equal
            if length == 0: continue
            # Initialise set of length combinations to explore
            length_comb = set()
            # Get length of possible next combination
            length2 = length
            # Check if score is possible
            while (length2-length) / max(length2, 1) <= (1-threshold):
                # Check if length is possible
                if length2 in lengths:
                    # If both are possible, add length as combination
                    length_comb.add(length2)
                # Increment next combination to check
                length2 += 1
            # Loop over all combinations of lengths
            for length2 in length_comb:
                # If lengths are equal, return combinations in self
                if length == length2:
                    yield from combinations(lengths.get(length), 2)
                # If lengths are not equal, return combinations between sets
                else:
                    a = lengths.get(length )
                    b = lengths.get(length2)
                    yield from ((x,y) for x in a for y in b)

    def map(self, fingerprints_test, fingerprints_train, verbose=False):
        """Map training fingerprints to testing fingerprints.

            Parameters
            ----------
            fingerprints_test : list
                List of fingerprints from which to map (keys).

            fingerprints_train : list
                List of fingerprints to which to map (values).

            verbose : boolean, default=False
                If set, prints progress

            Returns
            -------
            result : dict
                Dictionary of fingerprint_test -> closest_match
            """
        # Get unique fingerprints
        fingerprints_train = np.unique(fingerprints_train)
        fingerprints_test  = np.unique(fingerprints_test)

        # Create mappings
        mapping_train = dict()

        # Loop over fingerprints
        for fp in fingerprints_train:
            # Extract keys
            for key in fp.destinations | fp.certificates:
                # Add fingerprint to each key
                mapping_train[key] = mapping_train.get(key, set()) | set([fp])

        # Refine mapping to fp_test -> set([fps_train labels])
        mapping = dict()
        # Loop over all testing fingerprints
        for i, fp in enumerate(fingerprints_test):

            # Print progress if verbose
            if verbose:
                print("{}/{}".format(i+1, fingerprints_test.shape[0]), end='\r')

            # Initialise set
            matches = set()

            # Loop over all keys of fingerprint
            for key in fp.destinations | fp.certificates:
                # Get possible fingerprints
                matches |= mapping_train.get(key, set())

            # Initialise highest score
            highest_score = 0

            # Loop over all matches
            for match in matches:
                # Get score
                score = fp.compare(match)
                # If larger than highest score, replace match
                if score > highest_score:
                    mapping[fp] = match
                    highest_score = score

        # Return result
        return mapping

    def isin(self, fingerprints_test, fingerprints_train, similarity, verbose=False):
        """Check if testing fingerprints are in training fingerprints.

            Parameters
            ----------
            fingerprints_test : list
                List of fingerprints to check.

            fingerprints_train : list
                List of fingerprints to check against.

            similarity : float
                Minimum required similarity for mapping.

            verbose : boolean, default=False
                If set, prints progress

            Returns
            -------
            result : dict
                Dictionary of fingerprint_test -> True/False
            """
        # Get unique fingerprints
        fingerprints_train = np.unique(fingerprints_train)
        fingerprints_test  = np.unique(fingerprints_test)

        # Create mappings
        mapping_train = dict()

        # Loop over fingerprints
        for fp in fingerprints_train:
            # Extract keys
            for key in fp.destinations | fp.certificates:
                # Add fingerprint to each key
                mapping_train[key] = mapping_train.get(key, set()) | set([fp])

        # Refine mapping to fp_test -> True/False
        mapping = {fp: False for fp in fingerprints_test}
        # Loop over all testing fingerprints
        for i, fp in enumerate(fingerprints_test):

            # Print progress if verbose
            if verbose:
                print("{}/{}".format(i+1, fingerprints_test.shape[0]), end='\r')

            # Initialise set
            matches = set()

            # Loop over all keys of fingerprint
            for key in fp.destinations | fp.certificates:
                # Get possible fingerprints
                matches |= mapping_train.get(key, set())

            # Loop over all matches
            for match in matches:
                # Get score
                score = fp.compare(match)
                # If >= than similarity, set match to True
                if score >= similarity:
                    mapping[fp] = True
                    break

        # Return result
        return mapping
