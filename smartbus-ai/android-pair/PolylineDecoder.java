/*
 * Copyright (C) 2010 Paul Watts (paulcwatts@gmail.com)
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *      http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */
// Modified for SmartBus: Java port of OneBusAway Android, returning coordinate pairs.
package org.smartbus.chennai.lite;

import java.util.ArrayList;

final class PolylineDecoder {
    static double[][] decode(String encoded) {
        ArrayList<double[]> points = new ArrayList<>();
        int[] position = new int[2];
        int i = 0;
        while (i < encoded.length()) {
            for (int axis = 0; axis < 2; axis++) {
                int result = 0, shift = 0, b;
                do {
                    b = encoded.charAt(i++) - 63;
                    result |= (b & 0x1f) << shift;
                    shift += 5;
                } while (b >= 0x20);
                position[axis] += (result & 1) == 1 ? ~(result >> 1) : result >> 1;
            }
            points.add(new double[]{position[0]/1E5, position[1]/1E5});
        }
        return points.toArray(new double[points.size()][]);
    }
}
