# Seminar 1 Question 7)

class RLE:
    def encode(self, values):
        if len(values) == 0:
            return []

        result = []
        count = 1
        for i in range(1, len(values)):
            if values[i] == values[i-1]:
                count += 1
            else:
                result.append((values[i-1], count))
                count = 1

        # save the last run
        result.append((values[-1], count))
        return result

    def decode(self, encoded):
        values = []
        for value, count in encoded:
            values.extend([value] * count)
        return values
