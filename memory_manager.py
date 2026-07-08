from collections import OrderedDict, deque

from ai_model import AIPredictor
from database import Database

RECENCY_ALGOS = ("LRU", "MRU")


class VirtualMemoryManager:
    """
    Simulates a paged virtual memory system with a small TLB cache in
    front of main memory. Supports four page-replacement strategies:
    FIFO, LRU, MRU, and an AI-based predictor.
    """

    def __init__(self, frames=4, tlb_size=3):
        self.frames = frames
        self.tlb_size = tlb_size
        self.reset()

    def reset(self):
        self.memory = OrderedDict()
        self.tlb = OrderedDict()
        self.fifo_queue = deque()
        self.page_faults = 0
        self.history = []
        self.ai = AIPredictor()
        self.db = Database()

    def access_page(self, page, algo, user_id, username):
        self.history.append(page)

        # TLB HIT
        if page in self.tlb:
            self.tlb.move_to_end(page)
            if algo in RECENCY_ALGOS and page in self.memory:
                self.memory.move_to_end(page)
            return self.response("TLB HIT", page, algo, user_id, username)

        # MEMORY HIT
        if page in self.memory:
            if algo in RECENCY_ALGOS:
                self.memory.move_to_end(page)
            self.update_tlb(page)
            return self.response("MEMORY HIT", page, algo, user_id, username)

        # PAGE FAULT
        self.page_faults += 1

        if len(self.memory) >= self.frames:
            victim = self.choose_victim(page, algo)
            del self.memory[victim]
            self.tlb.pop(victim, None)

        self.memory[page] = f"Frame-{len(self.memory)}"
        self.fifo_queue.append(page)
        self.update_tlb(page)
        self.ai.train(self.history)

        return self.response("PAGE FAULT", page, algo, user_id, username)

    def choose_victim(self, incoming_page, algo):

        if algo == "FIFO":
            # Oldest page inserted, regardless of later hits
            while self.fifo_queue:
                candidate = self.fifo_queue.popleft()
                if candidate in self.memory:
                    return candidate
            return next(iter(self.memory))

        if algo == "LRU":
            # Least recently used = front of the ordered dict
            return next(iter(self.memory))

        if algo == "MRU":
            # Most recently used = back of the ordered dict
            return next(reversed(self.memory))

        # AI-based: ask the model what page is least likely to be needed
        # again soon; fall back to LRU if it isn't confident yet.
        predicted = self.ai.predict(incoming_page)
        if predicted in self.memory:
            return predicted
        return next(iter(self.memory))

    def update_tlb(self, page):
        self.tlb[page] = self.memory[page]
        if len(self.tlb) > self.tlb_size:
            self.tlb.popitem(last=False)

    def response(self, status, page, algo, user_id, username):

        thrashing = self.page_faults > len(self.history) * 0.5

        self.db.save_access(
            page,
            algo,
            status,
            self.page_faults,
            "YES" if thrashing else "NO",
            user_id,
            username,
        )

        return {
            "status": status,
            "page": page,
            "algorithm": algo,
            "memory": list(self.memory.keys()),
            "tlb": list(self.tlb.keys()),
            "page_faults": self.page_faults,
            "thrashing": thrashing,
        }

    # ----------------------------------------------------------------
    # Algorithm comparison simulator (Step 7)
    # Runs the same access sequence through all four algorithms in
    # isolated, in-memory sandboxes. Nothing here touches the database
    # or the live per-user session state above.
    # ----------------------------------------------------------------

    @staticmethod
    def simulate_all(sequence, frames=4):
        algos = ["FIFO", "LRU", "MRU", "AI"]
        return {algo: VirtualMemoryManager._simulate_single(sequence, frames, algo) for algo in algos}

    @staticmethod
    def _simulate_single(sequence, frames, algo):

        memory = OrderedDict()
        fifo_queue = deque()
        ai = AIPredictor()
        history = []
        faults = 0

        for page in sequence:
            history.append(page)

            if page in memory:
                if algo in RECENCY_ALGOS:
                    memory.move_to_end(page)
                continue

            faults += 1

            if len(memory) >= frames:
                if algo == "FIFO":
                    victim = None
                    while fifo_queue:
                        candidate = fifo_queue.popleft()
                        if candidate in memory:
                            victim = candidate
                            break
                    if victim is None:
                        victim = next(iter(memory))
                elif algo == "LRU":
                    victim = next(iter(memory))
                elif algo == "MRU":
                    victim = next(reversed(memory))
                else:
                    predicted = ai.predict(page)
                    victim = predicted if predicted in memory else next(iter(memory))

                del memory[victim]

            memory[page] = True
            fifo_queue.append(page)

            if algo == "AI":
                ai.train(history)

        return faults
