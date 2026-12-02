# Seminar 1 Question 5)
import numpy as np

class Zigzag:
    def to_list(self, matrix):
        rows, columns = matrix.shape

        solution = [[] for i in range(rows+columns-1)]

        for i in range(rows):
            for j in range(columns):
                sum = i+j
                if(sum % 2 == 0):

                    # add at beginning
                    solution[sum].insert(0, matrix[i][j])
                else:

                    # add at end of the list
                    solution[sum].append(matrix[i][j])

        return [x.item() for diagonal in solution for x in diagonal]

    def to_matrix(self, list, rows, columns):

        if len(list) != rows * columns:
            raise ValueError("The length of the list should equal rows*columns")
        matrix = np.zeros((rows, columns), dtype=np.asarray(list).dtype)

        k = 0
        for s in range(rows + columns - 1):
            # rows i that lie on diagonal s
            i_min = max(0, s - columns + 1)
            i_max = min(s, rows - 1)
            diagonal = range(i_min, i_max + 1)

            if s % 2 == 0:
                diagonal = reversed(diagonal)

            for i in diagonal:
                matrix[i][s - i] = list[k]
                k += 1

        return matrix
