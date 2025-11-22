"""
Generate Chatbot Training Data from Argo PostgreSQL Database
Creates Q&A pairs and intents for oceanographic queries
"""

import psycopg2
import pandas as pd
import json
from typing import List, Dict
from datetime import datetime
import numpy as np


class ArgoChatbotDataGenerator:
    """Generate training data for oceanography chatbot"""
    
    def __init__(self, db_config: Dict):
        self.db_config = db_config
        self.conn = None
        self.training_data = {
            'intents': []
        }
        
    def connect(self):
        """Connect to database"""
        try:
            self.conn = psycopg2.connect(**self.db_config)
            print("✓ Connected to database")
            return True
        except Exception as e:
            print(f"✗ Connection error: {e}")
            return False
    
    def generate_general_intents(self):
        """Generate general conversation intents"""
        
        general_intents = [
            {
                "tag": "greeting",
                "patterns": [
                    "Hi", "Hello", "Hey", "Good morning", "Good afternoon",
                    "Greetings", "What's up", "Howdy", "Hi there"
                ],
                "responses": [
                    "Hello! I'm your Argo oceanographic data assistant. How can I help you explore ocean data today?",
                    "Hi there! I can help you with Argo float data, ocean temperatures, salinity, and more. What would you like to know?"
                ]
            },
            {
                "tag": "goodbye",
                "patterns": [
                    "Bye", "Goodbye", "See you later", "Talk to you later",
                    "Farewell", "Take care", "Later", "Catch you later"
                ],
                "responses": [
                    "Goodbye! Happy ocean data exploring!",
                    "See you later! Feel free to come back with more oceanography questions!"
                ]
            },
            {
                "tag": "thanks",
                "patterns": [
                    "Thanks", "Thank you", "Thanks a lot", "Appreciate it",
                    "Much appreciated", "Thanks for your help"
                ],
                "responses": [
                    "You're welcome! Happy to help with ocean data!",
                    "My pleasure! Let me know if you need anything else about Argo data."
                ]
            },
            {
                "tag": "help",
                "patterns": [
                    "Help", "What can you do", "How can you help me",
                    "What are your capabilities", "What questions can I ask"
                ],
                "responses": [
                    "I can help you with: ocean temperatures, salinity levels, dissolved oxygen, locations of measurements, date ranges, platform information, and statistical summaries of Argo float data. Try asking about temperature in a specific region or time period!",
                    "You can ask me about temperature, salinity, oxygen levels, measurement locations, platforms, and time ranges in the Argo dataset. For example: 'What's the average temperature?' or 'Show me data from the Pacific Ocean'"
                ]
            }
        ]
        
        self.training_data['intents'].extend(general_intents)
    
    def generate_data_query_intents(self):
        """Generate intents for querying Argo data"""
        
        # Get actual statistics from database
        cursor = self.conn.cursor()
        
        # Get basic stats
        cursor.execute("""
            SELECT 
                COUNT(*) as total_profiles,
                COUNT(DISTINCT platform_number) as platforms,
                MIN(date_time) as min_date,
                MAX(date_time) as max_date,
                MIN(latitude) as min_lat,
                MAX(latitude) as max_lat,
                MIN(longitude) as min_lon,
                MAX(longitude) as max_lon
            FROM argo_profiles
        """)
        stats = cursor.fetchone()
        
        # Temperature stats
        cursor.execute("""
            SELECT 
                ROUND(AVG(temperature)::numeric, 2) as avg_temp,
                ROUND(MIN(temperature)::numeric, 2) as min_temp,
                ROUND(MAX(temperature)::numeric, 2) as max_temp
            FROM argo_profiles
            WHERE temperature IS NOT NULL
        """)
        temp_stats = cursor.fetchone()
        
        # Salinity stats
        cursor.execute("""
            SELECT 
                ROUND(AVG(salinity)::numeric, 2) as avg_sal,
                ROUND(MIN(salinity)::numeric, 2) as min_sal,
                ROUND(MAX(salinity)::numeric, 2) as max_sal
            FROM argo_profiles
            WHERE salinity IS NOT NULL
        """)
        sal_stats = cursor.fetchone()
        
        data_intents = [
            {
                "tag": "total_profiles",
                "patterns": [
                    "How many profiles are there",
                    "How much data do you have",
                    "Total number of measurements",
                    "How many data points",
                    "Size of dataset",
                    "Amount of data available"
                ],
                "responses": [
                    f"We have {stats[0]} profiles in the database from {stats[1]} different Argo floats.",
                    f"The database contains {stats[0]} oceanographic profiles collected by {stats[1]} platforms."
                ]
            },
            {
                "tag": "date_range",
                "patterns": [
                    "What is the date range",
                    "When was data collected",
                    "Time period of data",
                    "How old is the data",
                    "Latest data date",
                    "Data collection period"
                ],
                "responses": [
                    f"The data spans from {stats[2]} to {stats[3]}.",
                    f"We have data collected between {stats[2]} and {stats[3]}."
                ]
            },
            {
                "tag": "geographic_coverage",
                "patterns": [
                    "What regions are covered",
                    "Geographic coverage",
                    "Where is data from",
                    "Location coverage",
                    "Which oceans",
                    "Geographic extent"
                ],
                "responses": [
                    f"Data covers latitudes from {stats[4]}° to {stats[5]}° and longitudes from {stats[6]}° to {stats[7]}°.",
                    f"Geographic coverage: {stats[4]}°N to {stats[5]}°N latitude, {stats[6]}°E to {stats[7]}°E longitude."
                ]
            },
            {
                "tag": "average_temperature",
                "patterns": [
                    "What is the average temperature",
                    "Mean ocean temperature",
                    "Average temp",
                    "Typical temperature",
                    "Temperature average",
                    "Mean temperature in data"
                ],
                "responses": [
                    f"The average ocean temperature in our dataset is {temp_stats[0]}°C (ranging from {temp_stats[1]}°C to {temp_stats[2]}°C).",
                    f"Mean temperature: {temp_stats[0]}°C. The coldest measurement was {temp_stats[1]}°C and the warmest was {temp_stats[2]}°C."
                ]
            },
            {
                "tag": "average_salinity",
                "patterns": [
                    "What is the average salinity",
                    "Mean salinity",
                    "Typical salinity levels",
                    "Salinity average",
                    "Average salt content",
                    "Mean salinity in ocean"
                ],
                "responses": [
                    f"The average salinity is {sal_stats[0]} PSU (Practical Salinity Units), ranging from {sal_stats[1]} to {sal_stats[2]} PSU.",
                    f"Mean ocean salinity: {sal_stats[0]} PSU. Values range from {sal_stats[1]} to {sal_stats[2]} PSU."
                ]
            },
            {
                "tag": "what_is_argo",
                "patterns": [
                    "What is Argo",
                    "Tell me about Argo",
                    "What are Argo floats",
                    "Explain Argo program",
                    "What is the Argo project"
                ],
                "responses": [
                    "Argo is a global array of free-drifting profiling floats that measures temperature, salinity, and other properties of the ocean. The data helps monitor climate and ocean health.",
                    "The Argo program deploys autonomous floats that drift with ocean currents, diving to 2000m depth and surfacing to transmit oceanographic data via satellite."
                ]
            }
        ]
        
        self.training_data['intents'].extend(data_intents)
        cursor.close()
    
    def generate_region_based_intents(self):
        """Generate intents for region-based queries"""
        
        cursor = self.conn.cursor()
        
        # Get data for major ocean regions
        regions = [
            ("North Atlantic", 30, 60, -70, 0),
            ("South Atlantic", -60, -30, -70, 20),
            ("North Pacific", 0, 60, 120, -120),
            ("South Pacific", -60, 0, 120, -70),
            ("Indian Ocean", -30, 30, 40, 120),
            ("Arctic Ocean", 60, 90, -180, 180)
        ]
        
        region_intents = []
        
        for region_name, lat_min, lat_max, lon_min, lon_max in regions:
            cursor.execute(f"""
                SELECT 
                    COUNT(*) as count,
                    ROUND(AVG(temperature)::numeric, 2) as avg_temp,
                    ROUND(AVG(salinity)::numeric, 2) as avg_sal
                FROM argo_profiles
                WHERE latitude BETWEEN {lat_min} AND {lat_max}
                  AND longitude BETWEEN {lon_min} AND {lon_max}
                  AND temperature IS NOT NULL
                  AND salinity IS NOT NULL
            """)
            
            result = cursor.fetchone()
            
            if result[0] > 0:  # If there's data for this region
                region_intents.append({
                    "tag": f"region_{region_name.lower().replace(' ', '_')}",
                    "patterns": [
                        f"Data from {region_name}",
                        f"What about the {region_name}",
                        f"{region_name} temperature",
                        f"{region_name} salinity",
                        f"Tell me about {region_name}",
                        f"Information on {region_name}"
                    ],
                    "responses": [
                        f"In the {region_name}, we have {result[0]} profiles. Average temperature: {result[1]}°C, Average salinity: {result[2]} PSU.",
                        f"{region_name} data: {result[0]} measurements, mean temp {result[1]}°C, mean salinity {result[2]} PSU."
                    ]
                })
        
        self.training_data['intents'].extend(region_intents)
        cursor.close()
    
    def generate_parameter_intents(self):
        """Generate intents for oceanographic parameters"""
        
        cursor = self.conn.cursor()
        
        # Check which parameters have data
        cursor.execute("""
            SELECT 
                COUNT(*) FILTER (WHERE temperature IS NOT NULL) as temp_count,
                COUNT(*) FILTER (WHERE salinity IS NOT NULL) as sal_count,
                COUNT(*) FILTER (WHERE dissolved_oxygen IS NOT NULL) as oxy_count,
                COUNT(*) FILTER (WHERE chlorophyll_a IS NOT NULL) as chla_count,
                COUNT(*) FILTER (WHERE ph IS NOT NULL) as ph_count,
                COUNT(*) FILTER (WHERE nitrate IS NOT NULL) as nitrate_count
            FROM argo_profiles
        """)
        
        counts = cursor.fetchone()
        
        param_intents = [
            {
                "tag": "temperature_info",
                "patterns": [
                    "Tell me about temperature",
                    "Temperature data",
                    "What temperature measurements",
                    "Temperature information",
                    "Ocean temperature details"
                ],
                "responses": [
                    f"We have {counts[0]} temperature measurements. Temperature is measured in degrees Celsius and indicates ocean heat content.",
                    f"Temperature data: {counts[0]} profiles available. Ocean temperature affects marine life, weather patterns, and climate."
                ]
            },
            {
                "tag": "salinity_info",
                "patterns": [
                    "Tell me about salinity",
                    "Salinity data",
                    "What salinity measurements",
                    "Salinity information",
                    "Ocean salt content"
                ],
                "responses": [
                    f"We have {counts[1]} salinity measurements in Practical Salinity Units (PSU). Salinity affects ocean density and circulation.",
                    f"Salinity data: {counts[1]} profiles. Salinity is the salt content in seawater, crucial for understanding ocean currents."
                ]
            }
        ]
        
        if counts[2] > 0:
            param_intents.append({
                "tag": "oxygen_info",
                "patterns": [
                    "Dissolved oxygen",
                    "Oxygen levels",
                    "O2 data",
                    "Ocean oxygen",
                    "Tell me about oxygen"
                ],
                "responses": [
                    f"Dissolved oxygen data: {counts[2]} measurements. This indicates how much oxygen is available for marine life.",
                    f"We have {counts[2]} dissolved oxygen profiles. Low oxygen zones can indicate ocean 'dead zones'."
                ]
            })
        
        if counts[3] > 0:
            param_intents.append({
                "tag": "chlorophyll_info",
                "patterns": [
                    "Chlorophyll data",
                    "Phytoplankton",
                    "Chlorophyll-a",
                    "Ocean productivity",
                    "Tell me about chlorophyll"
                ],
                "responses": [
                    f"Chlorophyll-a data: {counts[3]} measurements. This indicates phytoplankton abundance and ocean productivity.",
                    f"We have {counts[3]} chlorophyll-a profiles measuring ocean primary productivity."
                ]
            })
        
        self.training_data['intents'].extend(param_intents)
        cursor.close()
    
    def generate_platform_intents(self):
        """Generate intents about Argo platforms/floats"""
        
        cursor = self.conn.cursor()
        
        cursor.execute("""
            SELECT 
                platform_number,
                COUNT(*) as profile_count,
                MIN(date_time) as first_measurement,
                MAX(date_time) as last_measurement
            FROM argo_profiles
            GROUP BY platform_number
            ORDER BY profile_count DESC
            LIMIT 5
        """)
        
        platforms = cursor.fetchall()
        
        platform_responses = []
        for plat in platforms:
            platform_responses.append(
                f"Platform {plat[0]}: {plat[1]} profiles from {plat[2]} to {plat[3]}"
            )
        
        platform_intents = [{
            "tag": "platform_list",
            "patterns": [
                "List platforms",
                "What floats are there",
                "Show me platforms",
                "Which Argo floats",
                "Platform information",
                "Available platforms"
            ],
            "responses": [
                f"Top platforms by profile count: {', '.join(platform_responses)}",
                f"Most active platforms: {', '.join(platform_responses[:3])}"
            ]
        }]
        
        self.training_data['intents'].extend(platform_intents)
        cursor.close()
    
    def generate_time_based_intents(self):
        """Generate intents for time-based queries"""
        
        cursor = self.conn.cursor()
        
        # Monthly averages
        cursor.execute("""
            SELECT 
                EXTRACT(MONTH FROM date_time) as month,
                ROUND(AVG(temperature)::numeric, 2) as avg_temp
            FROM argo_profiles
            WHERE temperature IS NOT NULL
            GROUP BY month
            ORDER BY month
        """)
        
        monthly_data = cursor.fetchall()
        
        time_intents = [
            {
                "tag": "recent_data",
                "patterns": [
                    "Latest measurements",
                    "Most recent data",
                    "Recent profiles",
                    "Latest data",
                    "Most recent measurements"
                ],
                "responses": [
                    "I can query the most recent data from the database. Would you like to know about recent temperature, salinity, or other parameters?",
                    "The most recent data available can be retrieved. What parameter are you interested in?"
                ]
            },
            {
                "tag": "seasonal_patterns",
                "patterns": [
                    "Seasonal patterns",
                    "Monthly averages",
                    "Seasonal variations",
                    "Temperature by month",
                    "Seasonal trends"
                ],
                "responses": [
                    f"Seasonal temperature patterns show variations throughout the year. {len(monthly_data)} months of data available.",
                    "Ocean temperature varies seasonally. I can provide monthly averages for any parameter."
                ]
            }
        ]
        
        self.training_data['intents'].extend(time_intents)
        cursor.close()
    
    def generate_all_intents(self):
        """Generate all training intents"""
        print("Generating training data...")
        
        self.generate_general_intents()
        print("✓ General intents generated")
        
        self.generate_data_query_intents()
        print("✓ Data query intents generated")
        
        self.generate_region_based_intents()
        print("✓ Region-based intents generated")
        
        self.generate_parameter_intents()
        print("✓ Parameter intents generated")
        
        self.generate_platform_intents()
        print("✓ Platform intents generated")
        
        self.generate_time_based_intents()
        print("✓ Time-based intents generated")
        
        print(f"\n✓ Total intents generated: {len(self.training_data['intents'])}")
    
    def save_training_data(self, filename='argo_chatbot_intents.json'):
        """Save training data to JSON"""
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(self.training_data, f, indent=2, ensure_ascii=False)
        print(f"✓ Training data saved to {filename}")
    
    def export_to_csv(self, filename='argo_chatbot_qa.csv'):
        """Export as Q&A pairs CSV"""
        qa_pairs = []
        
        for intent in self.training_data['intents']:
            tag = intent['tag']
            for pattern in intent['patterns']:
                for response in intent['responses']:
                    qa_pairs.append({
                        'question': pattern,
                        'answer': response,
                        'intent': tag
                    })
        
        df = pd.DataFrame(qa_pairs)
        df.to_csv(filename, index=False)
        print(f"✓ Q&A pairs exported to {filename}")
    
    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()


# Main execution
if __name__ == "__main__":
    
    print("=" * 60)
    print("ARGO CHATBOT TRAINING DATA GENERATOR")
    print("=" * 60)
    
    # Database configuration
    db_config = {
        'host': 'localhost',
        'database': 'argo_db',
        'user': 'postgres',
        'password': 'your_password',  # Change this!
        'port': 5432
    }
    
    # Generate training data
    generator = ArgoChatbotDataGenerator(db_config)
    
    if generator.connect():
        generator.generate_all_intents()
        generator.save_training_data('argo_chatbot_intents.json')
        generator.export_to_csv('argo_chatbot_qa.csv')
        generator.close()
        
        print("\n" + "=" * 60)
        print("TRAINING DATA GENERATED SUCCESSFULLY!")
        print("=" * 60)
        print("\nFiles created:")
        print("  1. argo_chatbot_intents.json - Full intent structure")
        print("  2. argo_chatbot_qa.csv - Q&A pairs for easy review")
        print("\nNext steps:")
        print("  1. Review the generated training data")
        print("  2. Add more custom patterns and responses")
        print("  3. Train your chatbot using these intents")
        print("  4. Test and iterate!")